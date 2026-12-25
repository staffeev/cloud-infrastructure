"""AI staffing assistant. MCP supplies CRM and policy data; AI drafts, code validates."""
import asyncio
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import traceback

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from openai import AsyncOpenAI
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from prometheus_client import Counter, Gauge, make_asgi_app

CRM_URL = os.getenv("CRM_MCP_URL", "http://crm-mcp:8000/mcp")
KNOWLEDGE_URL = os.getenv("KNOWLEDGE_MCP_URL", "http://knowledge-mcp:8000/mcp")
FREELLMAPI_HOST = os.getenv("FREELLMAPI_HOST", "host.docker.internal").strip()
FREELLMAPI_PORT = os.getenv("FREELLMAPI_PORT", "3001").strip()
LLM_BASE_URL = os.getenv(
    "LLM_BASE_URL",
    f"http://{FREELLMAPI_HOST}:{FREELLMAPI_PORT}/v1"
).strip().rstrip("/")
if LLM_BASE_URL and not LLM_BASE_URL.endswith("/v1"):
    LLM_BASE_URL += "/v1"
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "auto").strip() or "auto"
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "90"))

REQUESTS = Counter("dobrye_ruki_staffing_requests_total", "Количество обработанных заявок", ["result"])
ERRORS = Counter("dobrye_ruki_staffing_errors_total", "Ошибки обработки заявок")
DURATION = Gauge("dobrye_ruki_staffing_last_duration_seconds", "Длительность последней успешной обработки, секунды")
IN_PROGRESS = Gauge("dobrye_ruki_staffing_in_progress", "Количество выполняемых обработок")
REVIEWS = Counter("dobrye_ruki_staffing_reviews_total", "Решения координатора", ["decision"])
N8N_AUDIT_ERRORS = Counter("dobrye_ruki_n8n_audit_errors_total", "Ошибки n8n, записанные в журнал")

app = FastAPI(title="Dobrye Ruki Staffing Agent", version="1.0.0")
app.mount("/metrics", make_asgi_app())

class AnalyzeRequest(BaseModel):
    request_id: str

class ReviewRequest(BaseModel):
    request_id: str
    decision: str
    reviewer: str
    comment: str = ""

class AuditErrorRequest(BaseModel):
    workflow: str = "n8n"
    execution_id: str = ""
    message: str
    node: str = ""

async def call_mcp(url: str, tool: str, arguments: dict | None = None) -> Any:
    async with streamablehttp_client(url) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments or {})

            if result.isError:
                details = []
                for item in result.content or []:
                    if hasattr(item, "text"):
                        details.append(item.text)
                raise RuntimeError(
                    f"MCP tool {tool} вернул ошибку: {'; '.join(details)}"
                )

            structured = getattr(result, "structuredContent", None)

            if structured is not None:
                # MCP может оборачивать строку или список в {"result": ...}.
                if (
                    isinstance(structured, dict)
                    and set(structured.keys()) == {"result"}
                ):
                    return structured["result"]

                return structured

            if not result.content:
                return None

            item = result.content[0]

            if hasattr(item, "text"):
                raw = item.text
                try:
                    return json.loads(raw)
                except (ValueError, TypeError):
                    return raw

            return getattr(item, "model_dump", lambda: str(item))()

def parse_json(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        match = re.search(r"\{.*\}", cleaned, re.S)
        if not match:
            raise ValueError("Модель не вернула JSON-объект") from exc
        return json.loads(match.group(0))

def validate_plan(plan: dict, request: dict, candidates: list[dict]) -> dict:
    allowed = {v["id"]: v for v in candidates}
    used = set()
    positions = plan.get("positions")
    if not isinstance(positions, list):
        raise ValueError("В ответе модели отсутствует массив positions")
    normalized = []
    seen_roles = set()
    requested_roles = {p["role"]: p for p in request.get("positions", [])}
    for pos in positions:
        role = pos.get("role")
        if role in seen_roles:
            raise ValueError(f"Роль {role} повторяется в ответе модели")
        seen_roles.add(role)
        if role not in requested_roles:
            raise ValueError(f"Модель добавила неизвестную роль: {role}")
        assigned = pos.get("volunteer_ids", [])
        if not isinstance(assigned, list):
            raise ValueError(f"Некорректный список кандидатов для роли {role}")
        max_count = int(requested_roles[role]["count"])
        if len(assigned) > max_count:
            raise ValueError(f"Для роли {role} назначено больше людей, чем запрошено")
        valid_ids = []
        role_spec = requested_roles[role]
        required_skills = set(role_spec.get("skills", []))
        required_hours = int(role_spec.get("shift_hours", 0))
        for vid in assigned:
            if vid not in allowed:
                raise ValueError(f"Неизвестный ID волонтёра: {vid}")
            if vid in used:
                raise ValueError(f"Волонтёр {vid} назначен повторно")
            person = allowed[vid]
            if required_skills and not required_skills.intersection(person.get("skills", [])):
                raise ValueError(f"У волонтёра {vid} нет навыка для роли {role}")
            if int(person.get("max_hours", 0)) < required_hours:
                raise ValueError(f"Лимит часов волонтёра {vid} меньше смены роли {role}")
            used.add(vid)
            valid_ids.append(vid)
        normalized.append({
            "role": role,
            "requested_count": max_count,
            "volunteer_ids": valid_ids,
            "shortage": max(0, max_count - len(valid_ids)),
            "rationale": str(pos.get("rationale", ""))[:700]
        })
    # If model omitted a requested role, add it as an explicit shortage.
    existing = {p["role"] for p in normalized}
    for role, req in requested_roles.items():
        if role not in existing:
            normalized.append({
                "role": role, "requested_count": int(req["count"]),
                "volunteer_ids": [], "shortage": int(req["count"]),
                "rationale": "Роль не была обработана моделью; требуется проверка координатора."
            })
    return {
        "event_name": request.get("event_name"),
        "event_date": request.get("event_date"),
        "positions": normalized,
        "coordinator_notes": plan.get("coordinator_notes", []) if isinstance(plan.get("coordinator_notes", []), list) else [],
        "human_approval_required": True,
        "model_summary": str(plan.get("summary", ""))[:1200]
    }

async def make_ai_draft(request: dict, candidates: list[dict], policy: str) -> dict:
    if not (LLM_BASE_URL and LLM_API_KEY and LLM_MODEL):
        raise RuntimeError(
            "Не настроен FreeLLMAPI: проверьте LLM_API_KEY в .env. "
            "Адрес по умолчанию — http://host.docker.internal:3001/v1, "
            "модель по умолчанию — auto."
        )
    client = AsyncOpenAI(
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        timeout=LLM_TIMEOUT,
        max_retries=1
    )
    system = (
        "Ты — помощник координатора волонтёрского центра «Добрые руки». "
        "Подготовь только черновик расстановки. Не выполняй назначения и не отправляй сообщения. "
        "Верни только JSON-объект с ключами summary, positions, coordinator_notes. "
        "positions — массив объектов {role, volunteer_ids, rationale}. "
        "coordinator_notes — массив строк. Используй только переданные ID. "
        "Не назначай одного человека дважды. Учитывай max_hours и требования ролей. "
        "Если кандидатов не хватает, оставляй список короче запрошенного: код сам рассчитает дефицит."
    )
    payload = {
        "policy": policy,
        "event": request,
        "available_volunteers": candidates
    }
    response = await client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
        ],
        temperature=0.1
    )
    content = response.choices[0].message.content or ""
    return parse_json(content)

@app.get("/health")
async def health():
    return {"status": "ok", "llm_configured": bool(LLM_BASE_URL and LLM_API_KEY and LLM_MODEL)}

@app.post("/review")
async def review_draft(body: ReviewRequest):
    """Human-in-the-loop: persist coordinator decision through the CRM MCP server."""
    if body.decision not in {"approve", "reject"}:
        raise HTTPException(status_code=400, detail="decision должен быть approve или reject")
    if not body.request_id.strip() or not body.reviewer.strip():
        raise HTTPException(status_code=400, detail="request_id и reviewer обязательны")
    try:
        result = await call_mcp(CRM_URL, "review_staffing_draft", {
            "request_id": body.request_id,
            "decision": body.decision,
            "reviewer": body.reviewer,
            "comment": body.comment
        })
        REVIEWS.labels(decision=body.decision).inc()
        return {"status": result.get("status", "reviewed"), "result": result}
    except Exception as exc:
        ERRORS.inc()
        raise HTTPException(status_code=409, detail=str(exc))

@app.post("/audit/error")
async def audit_error(body: AuditErrorRequest):
    """Receive n8n Error Trigger payload and append a local audit record."""
    runtime = Path("/app/runtime")
    runtime.mkdir(parents=True, exist_ok=True)
    record = {
        "received_at": datetime.now(timezone.utc).isoformat(),
        "workflow": body.workflow,
        "execution_id": body.execution_id,
        "node": body.node,
        "message": body.message[:2000]
    }
    path = runtime / "n8n-errors.jsonl"
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\\n")
    N8N_AUDIT_ERRORS.inc()
    return {"saved": True, "file": path.name}

@app.get("/draft/{request_id}")
async def get_draft(request_id: str):
    """Read-only endpoint for coordinator preview."""
    path = Path("/app/runtime") / f"{request_id}-staffing-draft.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Черновик не найден")
    return json.loads(path.read_text(encoding="utf-8"))

@app.post("/analyze")
async def analyze(body: AnalyzeRequest):
    started = time.monotonic()
    IN_PROGRESS.inc()
    try:
        if not body.request_id.strip():
            raise HTTPException(status_code=400, detail="request_id обязателен")
        request = await call_mcp(
            CRM_URL, "get_event_request",
            {"request_id": body.request_id}
        )
        print(
            f"[DEBUG] request: type={type(request).__name__}, "
            f"value={repr(request)[:1500]}",
            flush=True
        )

        if not isinstance(request, dict):
            raise RuntimeError("CRM MCP вернул некорректную заявку")

        skills = sorted({
            s for p in request.get("positions", [])
            for s in p.get("skills", [])
        })

        candidates = await call_mcp(
            CRM_URL, "get_volunteer_candidates",
            {"event_date": request["event_date"], "required_skills": skills}
        )
        print(
            f"[DEBUG] candidates: type={type(candidates).__name__}, "
            f"value={repr(candidates)[:2000]}",
            flush=True
        )

        policy = await call_mcp(KNOWLEDGE_URL, "get_staffing_policy", {})
        print(
            f"[DEBUG] policy: type={type(policy).__name__}, "
            f"value={repr(policy)[:1000]}",
            flush=True
        )

        if not isinstance(candidates, list) or not isinstance(policy, str):
            raise RuntimeError(
                f"Некорректные типы MCP-ответов: "
                f"candidates={type(candidates).__name__}, "
                f"policy={type(policy).__name__}"
            )
        ai_plan = await make_ai_draft(request, candidates, policy)
        checked = validate_plan(ai_plan, request, candidates)
        saved = await call_mcp(CRM_URL, "save_staffing_draft", {
            "request_id": body.request_id, "plan": checked
        })
        duration = time.monotonic() - started
        DURATION.set(duration)
        REQUESTS.labels(result="success").inc()
        return {
            "status": "draft_pending_human_approval",
            "request_id": body.request_id,
            "duration_seconds": round(duration, 3),
            "plan": checked,
            "storage": saved
        }
    except HTTPException:
        ERRORS.inc()
        REQUESTS.labels(result="error").inc()
        raise
    except Exception as exc:
        traceback.print_exc()
        ERRORS.inc()
        REQUESTS.labels(result="error").inc()
        raise HTTPException(status_code=502, detail=str(exc))
    finally:
        IN_PROGRESS.dec()
