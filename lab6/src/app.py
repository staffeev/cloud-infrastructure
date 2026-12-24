import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import psycopg2
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from psycopg2.extras import RealDictCursor

DB_NAME = os.getenv("DB_NAME", "volunteer_crm")
DB_USER = os.getenv("DB_USER", "crm_app")
DB_PASSWORD = os.getenv("DB_PASSWORD", "change_me")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
PRIMARY_HOST = os.getenv("PRIMARY_DB_HOST", "postgres-primary")
REPLICA_HOST = os.getenv("REPLICA_DB_HOST", "postgres-replica")
INDEX_FILE = Path(__file__).parent / "templates" / "index.html"


class SignupRequest(BaseModel):
    volunteer_name: str = Field(default="Тестовый волонтёр", max_length=120)
    event_name: str = Field(default="Волонтёрская школа", max_length=180)
    volunteer_position: str = Field(default="Регистрация участников", max_length=120)


class LoadRequest(BaseModel):
    count: int = Field(default=500, ge=1, le=5000)


def connect(host: str):
    return psycopg2.connect(
        host=host,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=3,
    )


def ensure_schema() -> None:
    for attempt in range(60):
        try:
            with connect(PRIMARY_HOST) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS volunteer_event_signups (
                            id BIGSERIAL PRIMARY KEY,
                            volunteer_name TEXT NOT NULL,
                            event_name TEXT NOT NULL,
                            volunteer_position TEXT NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                        )
                        """
                    )
            return
        except Exception:
            if attempt == 59:
                raise
            time.sleep(2)


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_schema()
    yield


app = FastAPI(
    title="Volunteer CRM — replication demo",
    description=(
        "Учебный API для демонстрации потоковой репликации PostgreSQL. "
        "Запись выполняется на primary, чтение — с реплики."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(INDEX_FILE)


@app.get("/health", tags=["Служебные"])
def health():
    return {"status": "ok"}


@app.post("/api/signup", tags=["Записи волонтёров"], summary="Создать запись на primary")
def create_signup(payload: SignupRequest):
    name = payload.volunteer_name.strip()[:120] or "Тестовый волонтёр"
    event = payload.event_name.strip()[:180] or "Волонтёрская школа"
    position = payload.volunteer_position.strip()[:120] or "Регистрация участников"
    try:
        with connect(PRIMARY_HOST) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO volunteer_event_signups
                        (volunteer_name, event_name, volunteer_position)
                    VALUES (%s, %s, %s)
                    RETURNING id, created_at
                    """,
                    (name, event, position),
                )
                row_id, created_at = cur.fetchone()
        return {
            "ok": True,
            "id": row_id,
            "created_at": created_at.isoformat(),
            "written_to": PRIMARY_HOST,
        }
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "error": str(exc), "written_to": PRIMARY_HOST},
        )


@app.post("/api/load", tags=["Записи волонтёров"], summary="Создать пакет тестовых записей")
def load(payload: LoadRequest):
    count = payload.count
    rows = [
        (
            f"Тестовый волонтёр {i:04d}",
            f"Мероприятие для нагрузки #{i:04d}",
            "Помощь координатору",
        )
        for i in range(1, count + 1)
    ]
    try:
        with connect(PRIMARY_HOST) as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO volunteer_event_signups
                        (volunteer_name, event_name, volunteer_position)
                    VALUES (%s, %s, %s)
                    """,
                    rows,
                )
        return {"ok": True, "inserted": count, "written_to": PRIMARY_HOST}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "error": str(exc), "written_to": PRIMARY_HOST},
        )


@app.get("/api/signups", tags=["Записи волонтёров"], summary="Получить записи с реплики")
def signups(limit: int = Query(default=100, ge=1, le=500)):
    try:
        with connect(REPLICA_HOST) as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT id, volunteer_name, event_name, volunteer_position, created_at
                    FROM volunteer_event_signups
                    ORDER BY id DESC LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
                cur.execute("SELECT count(*) AS total FROM volunteer_event_signups")
                total = cur.fetchone()["total"]
        for row in rows:
            row["created_at"] = row["created_at"].isoformat()
        return {"ok": True, "total": total, "rows": rows, "read_from": REPLICA_HOST}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "error": str(exc), "read_from": REPLICA_HOST},
        )


@app.get("/api/status", tags=["Мониторинг"], summary="Состояние primary и replica")
def status() -> dict[str, Any]:
    result: dict[str, Any] = {
        "primary_host": PRIMARY_HOST,
        "replica_host": REPLICA_HOST,
    }
    for key, host in (("primary", PRIMARY_HOST), ("replica", REPLICA_HOST)):
        try:
            with connect(host) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT count(*) FROM volunteer_event_signups")
                    result[key + "_count"] = cur.fetchone()[0]
                    cur.execute("SELECT pg_is_in_recovery()")
                    result[key + "_is_standby"] = cur.fetchone()[0]
        except Exception as exc:
            result[key + "_error"] = str(exc)
    return result
