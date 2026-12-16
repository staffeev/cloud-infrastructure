from __future__ import annotations

import asyncio
import random
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

import time

from fastapi import Request

from .metrics import (
    HTTP_REQUESTS,
    HTTP_ERRORS,
    HTTP_REQUEST_DURATION,
    metrics_response,
)


app = FastAPI(
    title="CRM Добрые руки API",
    description="Тестовый API для лабораторной работы по мониторингу",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Prometheus middleware
# ---------------------------------------------------------------------------

@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    # Не учитываем сам endpoint метрик, чтобы не создавать лишние запросы.
    if request.url.path == "/metrics":
        return await call_next(request)

    start_time = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response

    finally:
        duration = time.perf_counter() - start_time

        # Используем шаблон маршрута, а не фактический URL.
        # Это предотвращает появление огромного количества labels.
        route = request.scope.get("route")
        endpoint = route.path if route else "unmatched"

        method = request.method
        status = str(status_code)

        HTTP_REQUESTS.labels(
            method=method,
            endpoint=endpoint,
            status=status,
        ).inc()

        if status_code >= 500:
            HTTP_ERRORS.labels(
                method=method,
                endpoint=endpoint,
                status=status,
            ).inc()

        HTTP_REQUEST_DURATION.labels(
            method=method,
            endpoint=endpoint,
        ).observe(duration)


# ---------------------------------------------------------------------------
# Демонстрационные данные
# ---------------------------------------------------------------------------

EVENTS = [
    {
        "id": 1,
        "name": "День открытых дверей",
        "date": "2026-12-20",
        "volunteers_needed": 20,
    },
    {
        "id": 2,
        "name": "Помощь на конференции",
        "date": "2026-12-22",
        "volunteers_needed": 15,
    },
    {
        "id": 3,
        "name": "Новогодний благотворительный сбор",
        "date": "2026-12-25",
        "volunteers_needed": 30,
    },
]

VOLUNTEERS = [
    {"id": 1, "name": "Иван", "status": "active"},
    {"id": 2, "name": "Мария", "status": "active"},
    {"id": 3, "name": "Алексей", "status": "inactive"},
]

ASSIGNMENTS = []
REPORTS = []


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

def current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()



# ---------------------------------------------------------------------------
# Prometheus metrics endpoint
# ---------------------------------------------------------------------------

@app.get("/metrics", include_in_schema=False)
async def prometheus_metrics():
    return metrics_response()


# ---------------------------------------------------------------------------
# Главная страница — панель управления тестовыми сценариями
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index():
    return """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>CRM — Monitoring Lab</title>
        <style>
            body {
                max-width: 850px;
                margin: 50px auto;
                padding: 0 20px;
                font-family: Arial, sans-serif;
                background: #f4f6f8;
                color: #20242a;
            }

            h1 { margin-bottom: 8px; }

            .description {
                color: #667085;
                margin-bottom: 30px;
            }

            .card {
                background: white;
                padding: 22px;
                margin-bottom: 16px;
                border-radius: 12px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
            }

            button {
                padding: 11px 18px;
                border: 0;
                border-radius: 7px;
                cursor: pointer;
                color: white;
                background: #2563eb;
                font-size: 14px;
            }

            button:hover { opacity: 0.85; }

            .error { background: #dc2626; }
            .slow { background: #d97706; }
            .load { background: #059669; }

            #result {
                margin-top: 20px;
                padding: 15px;
                background: #e9eef5;
                border-radius: 8px;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }

            code {
                background: #eef2f6;
                padding: 2px 5px;
                border-radius: 4px;
            }
        </style>
    </head>
    <body>
        <h1>CRM «Добрые руки»</h1>
        <p class="description">
            Панель управления тестовым API для лабораторной работы
            по мониторингу сервиса.
        </p>

        <div class="card">
            <h2>1. Ошибка сервера</h2>
            <p>
                Выполняет запрос, который намеренно завершается
                HTTP 500.
            </p>
            <button class="error" onclick="runScenario('/api/debug/error')">
                Создать ошибку
            </button>
        </div>

        <div class="card">
            <h2>2. Медленный запрос</h2>
            <p>
                Имитирует медленную операцию с задержкой от 1 до 3 секунд.
            </p>
            <button class="slow" onclick="runScenario('/api/debug/slow')">
                Создать задержку
            </button>
        </div>

        <div class="card">
            <h2>3. Нагрузка</h2>
            <p>
                Выполняет серию параллельных запросов к API мероприятий.
            </p>
            <button class="load" onclick="runScenario('/api/debug/load')">
                Создать нагрузку
            </button>
        </div>

        <div id="result">Результаты запросов появятся здесь.</div>

        <script>
            async function runScenario(path) {
                const result = document.getElementById("result");
                result.textContent = "Выполняется запрос: " + path;

                try {
                    const response = await fetch(path);
                    const body = await response.text();

                    result.textContent =
                        "HTTP " + response.status + "\\n" + body;
                } catch (error) {
                    result.textContent = "Ошибка запроса: " + error;
                }
            }
        </script>
    </body>
    </html>
    """


# ---------------------------------------------------------------------------
# Служебные endpoints
# ---------------------------------------------------------------------------

@app.get("/health/ready")
async def readiness_check():
    return {
        "status": "ready",
        "service": "crm-api",
        "timestamp": current_timestamp(),
    }


@app.get("/api/health/ready")
async def api_readiness_check():
    return await readiness_check()


# ---------------------------------------------------------------------------
# Основные endpoints CRM
# ---------------------------------------------------------------------------

@app.get("/api/events")
async def get_events():
    return {
        "items": EVENTS,
        "count": len(EVENTS),
    }


@app.get("/api/volunteers")
async def get_volunteers():
    return {
        "items": VOLUNTEERS,
        "count": len(VOLUNTEERS),
    }


@app.post("/api/assignments")
async def create_assignment(volunteer_id: int = 1, event_id: int = 1):
    volunteer = next(
        (item for item in VOLUNTEERS if item["id"] == volunteer_id),
        None,
    )
    event = next(
        (item for item in EVENTS if item["id"] == event_id),
        None,
    )

    if volunteer is None:
        raise HTTPException(status_code=404, detail="Волонтёр не найден")

    if event is None:
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")

    assignment = {
        "id": len(ASSIGNMENTS) + 1,
        "volunteer_id": volunteer_id,
        "event_id": event_id,
        "created_at": current_timestamp(),
    }

    ASSIGNMENTS.append(assignment)

    return {
        "message": "Волонтёр успешно записан на мероприятие",
        "assignment": assignment,
    }


@app.get("/api/assignments")
async def get_assignments():
    return {
        "items": ASSIGNMENTS,
        "count": len(ASSIGNMENTS),
    }


@app.post("/api/reports")
async def create_report():
    report = {
        "id": len(REPORTS) + 1,
        "created_at": current_timestamp(),
        "status": "generated",
    }

    REPORTS.append(report)

    return {
        "message": "Отчёт сформирован",
        "report": report,
    }


# ---------------------------------------------------------------------------
# Тестовые сценарии для мониторинга
# ---------------------------------------------------------------------------

@app.get("/api/debug/error")
async def generate_error():
    raise HTTPException(
        status_code=500,
        detail="Искусственно созданная ошибка для проверки мониторинга",
    )


@app.get("/api/debug/slow")
async def generate_slow_request():
    delay = random.uniform(1, 3)

    await asyncio.sleep(delay)

    return {
        "message": "Медленный запрос завершён",
        "delay_seconds": round(delay, 2),
    }


@app.get("/api/debug/load")
async def generate_load():
    request_count = 30

    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://crm-api",
        timeout=30.0,
    ) as client:
        responses = await asyncio.gather(
            *[
                client.get("/api/events")
                for _ in range(request_count)
            ]
        )

    successful = sum(
        1 for response in responses
        if response.status_code == 200
    )

    return {
        "message": "Нагрузка успешно сгенерирована",
        "total_requests": request_count,
        "successful_requests": successful,
    }