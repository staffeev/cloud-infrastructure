import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_healthz():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_create_and_list_request():
    response = client.post("/api/requests", json={
        "organization": "ИТМО",
        "event_name": "День открытых дверей",
        "volunteers_needed": 12
    })
    assert response.status_code == 201
    assert response.json()["id"] >= 1
    assert client.get("/api/requests").status_code == 200

def test_event_and_assignment():
    event = client.post("/api/events", json={"title": "Волонтерская школа", "status": "published"})
    assert event.status_code == 201
    assignment = client.post("/api/assignments", json={
        "volunteer": "Иван",
        "event_id": event.json()["id"]
    })
    assert assignment.status_code == 201

def test_assignment_requires_existing_event():
    response = client.post("/api/assignments", json={"volunteer": "Иван", "event_id": 99999})
    assert response.status_code == 404
