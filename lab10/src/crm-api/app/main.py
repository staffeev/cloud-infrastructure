from datetime import datetime, timezone
from typing import Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="Добрые руки — Volunteer CRM API",
    version="1.0.0",
    description="Учебная подсистема API CRM для учета волонтеров и мероприятий.",
)

class VolunteerRequest(BaseModel):
    organization: str = Field(min_length=2, max_length=120)
    event_name: str = Field(min_length=2, max_length=160)
    volunteers_needed: int = Field(ge=1, le=500)
    status: str = "new"

class Event(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    location: str
    date: str

class Assignment(BaseModel):
    volunteer: str
    event_id: int
    position: str

requests_store: dict[int, dict[str, Any]] = {}
events_store: dict[int, dict[str, Any]] = {
    1: {"id": 1, "title": "День открытых дверей ИТМО", "location": "Санкт-Петербург", "date": "2027-02-10"}
}
assignments_store: dict[int, dict[str, Any]] = {}
sequence = {"request": 1, "event": 2, "assignment": 1}

@app.get("/healthz")
@app.get("/health/ready")
@app.get("/health")
def health():
    return {"status": "ok", "service": "volunteer-crm-api"}

@app.get("/")
def root():
    return {"service": "Добрые руки", "component": "api", "version": app.version}

@app.get("/api/requests")
def list_requests():
    return list(requests_store.values())

@app.post("/api/requests", status_code=201)
def create_request(payload: VolunteerRequest):
    item = {"id": sequence["request"], **payload.model_dump(),
            "created_at": datetime.now(timezone.utc).isoformat()}
    requests_store[item["id"]] = item
    sequence["request"] += 1
    return item

@app.get("/api/events")
def list_events():
    return list(events_store.values())

@app.post("/api/events", status_code=201)
def create_event(payload: Event):
    item = {"id": sequence["event"], **payload.model_dump()}
    events_store[item["id"]] = item
    sequence["event"] += 1
    return item

@app.get("/api/assignments")
def list_assignments():
    return list(assignments_store.values())

@app.post("/api/assignments", status_code=201)
def create_assignment(payload: Assignment):
    if payload.event_id not in events_store:
        raise HTTPException(status_code=404, detail="Event not found")
    item = {"id": sequence["assignment"], **payload.model_dump()}
    assignments_store[item["id"]] = item
    sequence["assignment"] += 1
    return item

@app.get("/api/demo/delay")
def demo_delay():
    import time
    time.sleep(2.5)
    return {"delay_seconds": 2.5}

@app.get("/api/demo/error")
def demo_error():
    raise HTTPException(status_code=500, detail="Intentional demo error")
