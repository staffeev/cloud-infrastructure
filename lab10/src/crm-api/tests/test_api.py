from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_create_and_list_request():
    payload = {
        "organization": "ИТМО",
        "event_name": "Волонтерское сопровождение",
        "volunteers_needed": 12,
    }
    created = client.post("/api/requests", json=payload)
    assert created.status_code == 201
    assert created.json()["event_name"] == payload["event_name"]
    listed = client.get("/api/requests")
    assert any(item["event_name"] == payload["event_name"] for item in listed.json())

def test_assignment_requires_existing_event():
    response = client.post("/api/assignments", json={
        "volunteer": "Тестовый волонтер",
        "event_id": 99999,
        "position": "Навигация",
    })
    assert response.status_code == 404

def test_list_seed_event():
    response = client.get("/api/events")
    assert response.status_code == 200
    assert response.json()[0]["title"] == "День открытых дверей ИТМО"
