import os
import time
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import psycopg2

DB = dict(
    dbname=os.getenv("DB_NAME", "volunteer_crm"),
    user=os.getenv("DB_USER", "crm_app"),
    password=os.getenv("DB_PASSWORD", ""),
    port=int(os.getenv("DB_PORT", "5432")),
    connect_timeout=2,
)
PRIMARY = os.getenv("PRIMARY_DB_HOST", "postgres-primary")
REPLICA = os.getenv("REPLICA_DB_HOST", "postgres-replica")
PORT = int(os.getenv("EXPORTER_PORT", "9187"))
lock = threading.Lock()
metrics = {}

def query(host, sql):
    params = dict(DB, host=host)
    with psycopg2.connect(**params) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()

def collect():
    global metrics
    m = {
        "pg_primary_up": 0, "pg_replica_up": 0,
        "pg_replication_lag_bytes": 0, "pg_replica_replay_paused": 0,
        "pg_database_size_bytes": 0, "pg_active_connections": 0,
    }
    try:
        rows = query(PRIMARY, """
            SELECT pg_database_size(current_database()),
                   (SELECT count(*) FROM pg_stat_activity),
                   COALESCE((SELECT pg_wal_lsn_diff(sent_lsn, replay_lsn)
                     FROM pg_stat_replication ORDER BY application_name LIMIT 1), 0)
        """)
        m["pg_primary_up"] = 1
        m["pg_database_size_bytes"], m["pg_active_connections"], m["pg_replication_lag_bytes"] = rows[0]
    except Exception:
        pass
    try:
        rows = query(REPLICA, "SELECT pg_is_wal_replay_paused()")
        m["pg_replica_up"] = 1
        m["pg_replica_replay_paused"] = int(rows[0][0])
    except Exception:
        pass
    with lock:
        metrics = m

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/metrics", "/"):
            self.send_response(404); self.end_headers(); return
        with lock:
            snapshot = dict(metrics)
        body = "# HELP lab6_postgres_metrics PostgreSQL replication lab metrics\n"
        body += "# TYPE lab6_postgres_metrics gauge\n"
        for name, value in snapshot.items():
            value = 0 if value is None else value
            body += f"{name} {float(value)}\n"
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *_):
        pass

def loop():
    while True:
        collect()
        time.sleep(3)

if __name__ == "__main__":
    collect()
    threading.Thread(target=loop, daemon=True).start()
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
