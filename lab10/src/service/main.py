from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
import asyncio

app = FastAPI(
    title="Добрые руки — Volunteer CRM API",
    version="1.0.0",
    description="Учебная подсистема API для учета волонтерских заявок, мероприятий и назначений.",
)

class RequestIn(BaseModel):
    organization: str = Field(min_length=2, max_length=120)
    event_name: str = Field(min_length=2, max_length=160)
    volunteers_needed: int = Field(ge=1, le=500)

class EventIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    status: Literal["draft", "published", "completed"] = "draft"

class AssignmentIn(BaseModel):
    volunteer: str = Field(min_length=2, max_length=120)
    event_id: int = Field(ge=1)

requests_store = []
events_store = []
assignments_store = []

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "volunteer-crm-api"}

@app.get("/api")
def api_root():
    return {"service": "Добрые руки", "version": "1.0.0"}

@app.get("/api/requests")
def list_requests():
    return {"items": requests_store, "count": len(requests_store)}

@app.post("/api/requests", status_code=201)
def create_request(item: RequestIn):
    record = {"id": len(requests_store) + 1, **item.model_dump()}
    requests_store.append(record)
    return record

@app.get("/api/events")
def list_events():
    return {"items": events_store, "count": len(events_store)}

@app.post("/api/events", status_code=201)
def create_event(item: EventIn):
    record = {"id": len(events_store) + 1, **item.model_dump()}
    events_store.append(record)
    return record

@app.post("/api/assignments", status_code=201)
def create_assignment(item: AssignmentIn):
    if not any(event["id"] == item.event_id for event in events_store):
        raise HTTPException(status_code=404, detail="Мероприятие не найдено")
    record = {"id": len(assignments_store) + 1, **item.model_dump()}
    assignments_store.append(record)
    return record

@app.get("/api/assignments")
def list_assignments():
    return {"items": assignments_store, "count": len(assignments_store)}

@app.get("/api/demo/delay")
async def demo_delay():
    await asyncio.sleep(2.5)
    return {"status": "completed", "operation": "slow-dependency"}

@app.get("/api/demo/error")
def demo_error():
    raise HTTPException(status_code=500, detail="Демонстрационная ошибка")
