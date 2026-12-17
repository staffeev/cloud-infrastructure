import asyncio
import json
import logging
import os
import random
import time
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "volunteer-crm-api")
LOG_PATH = os.getenv("LOG_PATH", "/var/log/crm/app.log")

# OpenTelemetry: one service resource, OTLP export to Jaeger.
provider = TracerProvider(resource=Resource.create({
    "service.name": SERVICE_NAME,
    "service.version": "1.0.0",
    "deployment.environment": "lab",
}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(
    endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger:4317"),
    insecure=True,
)))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)
HTTPXClientInstrumentor().instrument()

class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        span = trace.get_current_span()
        ctx = span.get_span_context()
        trace_id = f"{ctx.trace_id:032x}" if ctx and ctx.is_valid else None
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "message": record.getMessage(),
            "service": SERVICE_NAME,
            "trace_id": trace_id,
        }
        if hasattr(record, "event"):
            payload["event"] = record.event
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)

logger = logging.getLogger("volunteer_crm")
logger.setLevel(logging.INFO)
logger.handlers.clear()
formatter = JsonFormatter()
stream = logging.StreamHandler()
stream.setFormatter(formatter)
logger.addHandler(stream)
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
file_handler = RotatingFileHandler(LOG_PATH, maxBytes=5_000_000, backupCount=3)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)
logger.propagate = False

REQUESTS = Counter(
    "crm_http_requests_total", "Total HTTP requests",
    ["method", "path", "status"]
)
ERRORS = Counter(
    "crm_http_errors_total", "HTTP 5xx responses",
    ["method", "path"]
)
LATENCY = Histogram(
    "crm_http_request_duration_seconds", "HTTP request duration",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10)
)

app = FastAPI(
    title="Добрые руки — CRM API",
    description="Учебная заглушка API для мониторинга волонтерской CRM.",
    version="1.0.0",
)

class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        except Exception:
            logger.exception("Unhandled request exception")
            raise
        finally:
            elapsed = time.perf_counter() - started
            path = request.url.path
            REQUESTS.labels(request.method, path, str(status)).inc()
            LATENCY.labels(request.method, path).observe(elapsed)
            if status >= 500:
                ERRORS.labels(request.method, path).inc()
            logger.info(
                "HTTP request completed",
                extra={"event": "http_request",}
            )

app.add_middleware(MetricsMiddleware)
FastAPIInstrumentor.instrument_app(app, excluded_urls="metrics")


@app.middleware("http")
async def add_http_status_to_span(request, call_next):
    response = await call_next(request)

    span = trace.get_current_span()

    if span and span.is_recording():
        span.set_attribute(
            "http.response.status_code",
            response.status_code
        )

        # Совместимость со старой семантикой OpenTelemetry
        span.set_attribute(
            "http.status_code",
            response.status_code
        )

        if response.status_code >= 500:
            span.set_status(
                Status(StatusCode.ERROR, f"HTTP {response.status_code}")
            )

    return response

@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse("""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Добрые руки — мониторинг API</title>
<style>
body{font:16px system-ui;max-width:900px;margin:40px auto;padding:0 20px;background:#f4f7f5;color:#183027}
.card{background:white;border-radius:14px;padding:24px;box-shadow:0 4px 20px #163c2012}
button{border:0;border-radius:9px;padding:12px 18px;margin:6px;cursor:pointer;font-weight:600}
.error{background:#ffe0e0}.slow{background:#fff0c2}.load{background:#d9f4e3}
a{color:#176b45}pre{white-space:pre-wrap;background:#f4f7f5;padding:12px;border-radius:8px}
</style></head><body><div class="card">
<h1>Добрые руки — API волонтерской CRM</h1>
<p>Учебная заглушка подсистемы <code>api</code>. Действия ниже генерируют метрики, JSON-логи и OpenTelemetry-трейсы.</p>
<h2>Сценарии мониторинга</h2>
<button class="error" onclick="run('/api/demo/error')">Создать ошибку (HTTP 500)</button>
<button class="slow" onclick="run('/api/demo/delay')">Создать задержку (2,5 с)</button>
<button class="load" onclick="run('/api/demo/load')">Нагрузка (пачка запросов)</button>
<div id="result"><p>Результат выполнения появится здесь.</p></div>
<h2>Предметные эндпоинты</h2>
<ul><li><code>GET /api/requests</code> — заявки организаторов</li>
<li><code>GET /api/events</code> — мероприятия</li>
<li><code>GET /api/assignments</code> — записи волонтеров</li></ul>
<p><a href="/docs">Swagger UI</a> · <a href="/metrics">Prometheus metrics</a> · <a href="/health/ready">Health check</a></p>
</div><script>
async function run(path){const box=document.getElementById('result');box.textContent='Выполняется: '+path;
try{const r=await fetch(path,{method:path.endsWith('/load')?'POST':'GET'});const t=await r.text();box.innerHTML='<pre>HTTP '+r.status+'\\n'+t+'</pre>';}
catch(e){box.textContent='Ошибка запроса: '+e;}}
</script></body></html>""")

@app.get("/health/ready")
async def health():
    return {"status": "ok", "service": SERVICE_NAME}

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/api/requests")
async def requests():
    logger.info("Organizer requests listed", extra={"event": "requests_list"})
    return {"items": [{"id": 101, "status": "review"}, {"id": 102, "status": "approved"}]}

@app.get("/api/events")
async def events():
    logger.info("Volunteer events listed", extra={"event": "events_list"})
    return {"items": [{"id": 42, "title": "Городской субботник"}, {"id": 43, "title": "Помощь на форуме"}]}

@app.get("/api/assignments")
async def assignments():
    logger.info("Volunteer assignments listed", extra={"event": "assignments_list"})
    return {"items": [{"id": 501, "event_id": 42, "volunteer_id": 7}]}

@app.get("/api/demo/error")
async def demo_error():
    with tracer.start_as_current_span("create-demo-error") as span:
        span.set_attribute("crm.demo", "error")
        span.set_status(Status(StatusCode.ERROR, "Deliberate demonstration error"))
        logger.error("Deliberate demonstration error", extra={"event": "demo_error"})
        return JSONResponse(
            status_code=500,
            content={"error": "demo_error", "detail": "Искусственно созданная ошибка для проверки мониторинга."}
        )

@app.get("/api/demo/delay")
async def demo_delay():
    with tracer.start_as_current_span("slow-dependency") as span:
        span.set_attribute("dependency.name", "volunteer-schedule-generator")
        span.set_attribute("crm.demo", "delay")
        await asyncio.sleep(2.5)
        logger.warning("Slow schedule generation completed", extra={"event": "demo_delay"})
    return {"status": "completed", "delay_seconds": 2.5}

@app.post("/api/demo/load")
async def demo_load(request: Request):
    # Send bounded parallel requests to the service itself. These are ordinary
    # domain API calls and therefore pass through the same instrumentation.
    base = str(request.base_url).rstrip("/")
    count = int(os.getenv("LOAD_REQUEST_COUNT", "60"))
    semaphore = asyncio.Semaphore(15)
    async with httpx.AsyncClient(timeout=10.0) as client:
        async def one(i: int):
            async with semaphore:
                path = ("/api/events" if i % 3 else "/api/requests")
                try:
                    return await client.get(base + path)
                except httpx.HTTPError as exc:
                    logger.warning("Load request failed: %s", exc)
                    return None
        results = await asyncio.gather(*(one(i) for i in range(count)))
    ok = sum(1 for r in results if r is not None and r.status_code < 500)
    logger.info("Load test batch completed", extra={"event": "load_batch"})
    return {"generated_requests": count, "successful": ok, "failed": count - ok}

@app.post("/internal/alerts")
async def receive_alerts(payload: dict):
    # Local webhook target for Alertmanager: makes notification delivery visible
    # in the application JSON log without requiring an external chat/mail account.
    alerts = payload.get("alerts", [])
    for alert in alerts:
        logger.warning(
            "Alertmanager notification: %s (%s)",
            alert.get("labels", {}).get("alertname", "unknown"),
            alert.get("status", payload.get("status", "unknown")),
            extra={"event": "alertmanager_webhook"}
        )
    return {"received": len(alerts)}
