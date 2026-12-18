import json
import os
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from confluent_kafka import Producer

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9093")
TOPIC = os.getenv("KAFKA_TOPIC", "volunteer-requests")
SERVICE_NAME = os.getenv("SERVICE_NAME", "api-service")
producer = Producer({"bootstrap.servers": BOOTSTRAP, "client.id": SERVICE_NAME})
app = FastAPI(title="Добрые руки — создание заявок")
recent = []

class RequestPayload(BaseModel):
    event_name: str = "Университетская конференция"
    volunteers_needed: int = 12
    organizer: str = "Иван"

@app.get("/healthz")
def health():
    return {"status": "ok", "service": SERVICE_NAME}

@app.get("/", response_class=HTMLResponse)
def index():
    rows = "".join(
        f"<tr><td>{x['request_id']}</td><td>{x['event_name']}</td><td>{x['partition']}</td><td>{x['offset']}</td></tr>"
        for x in recent[:20]
    ) or "<tr><td colspan='4'>Пока заявок нет. Нажмите кнопку выше.</td></tr>"
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>Добрые руки — заявки</title><style>
    body{{font:16px system-ui;background:#f3f6f4;color:#17231b;margin:0;padding:32px}}
    main{{max-width:900px;margin:auto}}.card{{background:white;padding:24px;border-radius:16px;box-shadow:0 4px 20px #0001;margin:18px 0}}
    input{{padding:11px;border:1px solid #ccd5ce;border-radius:8px;margin:6px;width:95%;box-sizing:border-box}}
    button{{background:#18794e;color:white;border:0;border-radius:9px;padding:12px 20px;font-weight:700;cursor:pointer}}
    table{{width:100%;border-collapse:collapse}}td,th{{padding:10px;border-bottom:1px solid #e6ece7;text-align:left}}code{{background:#edf3ef;padding:3px 6px;border-radius:5px}}
    #result{{white-space:pre-wrap;margin-top:12px}}</style></head><body><main>
    <h1>Добрые руки · Сервис заявок</h1><p>Сервис API · топик <code>{TOPIC}</code></p>
    <section class="card"><h2>Создать заявку на волонтёров</h2>
    <label>Мероприятие<input id="event" value="Университетская конференция"></label>
    <label>Количество волонтёров<input id="count" type="number" min="1" value="12"></label>
    <label>Организатор<input id="organizer" value="Иван"></label>
    <button onclick="createRequest()">Опубликовать событие в Kafka</button><div id="result"></div></section>
    <section class="card"><h2>Последние опубликованные заявки</h2><table><thead><tr><th>Request ID</th><th>Мероприятие</th><th>Partition</th><th>Offset</th></tr></thead><tbody>{rows}</tbody></table></section>
    <p>Проверка API: <code>/healthz</code></p></main>
    <script>
    async function createRequest(){{
      const out=document.getElementById('result');out.textContent='Отправка...';
      try{{
        const r=await fetch('/requests',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{
          event_name:document.getElementById('event').value,
          volunteers_needed:Number(document.getElementById('count').value),
          organizer:document.getElementById('organizer').value
        }})}});
        const data=await r.json();out.textContent=JSON.stringify(data,null,2);
        if(r.ok)setTimeout(()=>location.reload(),1200);
      }}catch(e){{out.textContent='Ошибка: '+e}}
    }}
    </script></body></html>"""

@app.post("/requests")
def create_request(payload: RequestPayload):
    request_id = "REQ-" + uuid.uuid4().hex[:8].upper()
    event = {
        "request_id": request_id,
        "event_name": payload.event_name,
        "volunteers_needed": payload.volunteers_needed,
        "organizer": payload.organizer,
        "status": "NEW",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    delivery = {}
    def callback(err, msg):
        if err:
            delivery["error"] = str(err)
        else:
            delivery.update(partition=msg.partition(), offset=msg.offset())
    producer.produce(TOPIC, key=request_id, value=json.dumps(event, ensure_ascii=False), callback=callback)
    remaining = producer.flush(10)
    if remaining or "error" in delivery:
        return JSONResponse({"error": delivery.get("error", "Kafka delivery timeout")}, status_code=503)
    result = {**event, **delivery, "topic": TOPIC}
    recent.insert(0, result)
    del recent[20:]
    return result
