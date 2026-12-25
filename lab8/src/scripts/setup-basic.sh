#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ES="${ES_URL:-http://localhost:9200}"
wait_for_es() {
  echo "Ожидание Elasticsearch..."
  until curl -fsS "$ES" >/dev/null; do sleep 3; done
}
wait_for_es
echo "== Cluster health =="
curl -fsS "$ES/_cluster/health?pretty"
echo "== Create mapping index =="
curl -fsS -X PUT "$ES/volunteer-logs" -H 'Content-Type: application/json' --data-binary "@$ROOT/src/elasticsearch/logs-mapping.json"
echo
echo "== Load 50 sample records =="
"$ROOT/src/scripts/bulk-load.sh" volunteer-logs
echo "Готово. Открой Kibana: http://localhost:5601"
