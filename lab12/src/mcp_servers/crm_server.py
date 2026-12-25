"""Mock CRM MCP server: reads demo request/candidates and stores draft plans."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from mcp.server.fastmcp import FastMCP

DATA = Path(os.getenv("CRM_DATA_DIR", "/app/data"))
RUNTIME = Path("/app/runtime")
server = FastMCP("dobrye-ruki-crm", host="0.0.0.0", port=8000, stateless_http=True, json_response=True)

def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

@server.tool()
def get_event_request(request_id: str) -> dict:
    """Получить заявку организатора по ID. Вход: request_id."""
    requests = load("event_requests.json")["requests"]
    if request_id not in requests:
        raise ValueError(f"Заявка {request_id} не найдена")
    return requests[request_id]

@server.tool()
def get_volunteer_candidates(event_date: str, required_skills: list[str]) -> list[dict]:
    """Получить доступных волонтёров на дату и по навыкам. Вход: event_date, required_skills."""
    volunteers = load("volunteers.json")["volunteers"]
    result = []
    for person in volunteers:
        if event_date in person["availability"]:
            if not required_skills or set(required_skills).intersection(person["skills"]):
                result.append(person)
    return result

@server.tool()
def save_staffing_draft(request_id: str, plan: dict) -> dict:
    """Сохранить черновик расстановки для ручной проверки. Вход: request_id, plan."""
    RUNTIME.mkdir(parents=True, exist_ok=True)
    path = RUNTIME / f"{request_id}-staffing-draft.json"
    payload = {"request_id": request_id, "status": "draft_pending_human_approval", "plan": plan}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"saved": True, "status": payload["status"], "file": path.name}


@server.tool()
def review_staffing_draft(request_id: str, decision: str, reviewer: str, comment: str = "") -> dict:
    """Утвердить или отклонить черновик координатором. Вход: request_id, decision (approve/reject), reviewer, comment."""
    if decision not in {"approve", "reject"}:
        raise ValueError("decision должен быть approve или reject")
    path = RUNTIME / f"{request_id}-staffing-draft.json"
    if not path.exists():
        raise ValueError(f"Черновик для заявки {request_id} не найден")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("status") != "draft_pending_human_approval":
        raise ValueError(f"Черновик уже обработан: {payload.get('status')}")
    payload["status"] = "approved" if decision == "approve" else "rejected"
    payload["review"] = {
        "decision": decision,
        "reviewer": reviewer.strip()[:120],
        "comment": comment.strip()[:1000],
        "reviewed_at": datetime.now(timezone.utc).isoformat()
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"saved": True, "request_id": request_id, "status": payload["status"], "review": payload["review"]}

if __name__ == "__main__":
    server.run(transport="streamable-http")
