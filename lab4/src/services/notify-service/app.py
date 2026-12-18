import json
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from confluent_kafka import Consumer, KafkaException

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9093")
TOPIC = os.getenv("KAFKA_TOPIC", "volunteer-requests")
GROUP_ID = os.getenv("KAFKA_GROUP_ID", "notify-processors")
INSTANCE = os.getenv("INSTANCE_NAME", "volunteer-worker")
DELAY_MS = int(os.getenv("PROCESSING_DELAY_MS", "3000"))

app = FastAPI(title=f"Добрые руки — обработчик {INSTANCE}")
processed = deque(maxlen=50)
state = {"status": "starting", "last_error": None, "received": 0}
lock = threading.Lock()
stop_event = threading.Event()

def consume_loop():
    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "group.id": GROUP_ID,
        "client.id": INSTANCE,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "session.timeout.ms": 10000,
        "max.poll.interval.ms": 300000
    })
    try:
        consumer.subscribe([TOPIC])
        with lock:
            state["status"] = "running"
        while not stop_event.is_set():
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                with lock:
                    state["last_error"] = str(msg.error())
                continue
            try:
                event = json.loads(msg.value().decode("utf-8"))
                time.sleep(DELAY_MS / 1000)
                record = {
                    "request_id": event.get("request_id"),
                    "event_name": event.get("event_name"),
                    "volunteers_needed": event.get("volunteers_needed"),
                    "partition": msg.partition(),
                    "offset": msg.offset(),
                    "instance": INSTANCE,
                    "processed_at": datetime.now(timezone.utc).isoformat()
                }
                # Commit only after simulated business processing succeeds.
                consumer.commit(message=msg, asynchronous=False)
                with lock:
                    processed.appendleft(record)
                    state["received"] += 1
                    state["last_error"] = None
            except Exception as exc:
                with lock:
                    state["last_error"] = str(exc)
    except Exception as exc:
        with lock:
            state["status"] = "error"
            state["last_error"] = str(exc)
    finally:
        with lock:
            state["status"] = "stopped"
        consumer.close()

@app.on_event("startup")
def start_consumer():
    thread = threading.Thread(target=consume_loop, daemon=True)
    thread.start()

@app.on_event("shutdown")
def stop_consumer():
    stop_event.set()

@app.get("/healthz")
def health():
    with lock:
        return {"status": state["status"], "instance": INSTANCE, "group": GROUP_ID}

@app.get("/", response_class=HTMLResponse)
def index():
    with lock:
        records = list(processed)
        snapshot = dict(state)
    rows = "".join(
        f"<tr><td>{r['request_id']}</td><td>{r['event_name']}</td><td>{r['partition']}</td><td>{r['offset']}</td><td>{r['instance']}</td></tr>"
        for r in records
    ) or "<tr><td colspan='5'>Ожидание заявок из Kafka...</td></tr>"
    error = snapshot["last_error"] or "нет"
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta http-equiv="refresh" content="4">
    <meta name="viewport" content="width=device-width"><title>{INSTANCE} — обработчик уведомлений</title><style>
    body{{font:16px system-ui;background:#f3f6f4;color:#17231b;margin:0;padding:32px}}main{{max-width:1000px;margin:auto}}
    .card{{background:white;padding:24px;border-radius:16px;box-shadow:0 4px 20px #0001;margin:18px 0}}
    .badge{{display:inline-block;background:#d9f7e6;color:#146c43;padding:6px 12px;border-radius:20px}}
    table{{width:100%;border-collapse:collapse}}td,th{{padding:10px;border-bottom:1px solid #e6ece7;text-align:left}}code{{background:#edf3ef;padding:3px 6px;border-radius:5px}}
    </style></head><body><main><h1>Добрые руки · Обработчик уведомлений</h1>
    <p>Экземпляр <code>{INSTANCE}</code> · группа <code>{GROUP_ID}</code> · топик <code>{TOPIC}</code></p>
    <section class="card"><h2>Состояние</h2><span class="badge">{snapshot['status']}</span>
    <p>Успешно обработано этим экземпляром: <b>{snapshot['received']}</b></p>
    <p>Последняя ошибка: {error}</p><p>Страница обновляется каждые 4 секунды.</p></section>
    <section class="card"><h2>Обработанные заявки</h2><table><thead><tr><th>Request ID</th><th>Мероприятие</th><th>Partition</th><th>Offset</th><th>Экземпляр</th></tr></thead><tbody>{rows}</tbody></table></section>
    </main></body></html>"""
