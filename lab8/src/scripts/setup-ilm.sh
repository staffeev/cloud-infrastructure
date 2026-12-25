#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ES="${ES_URL:-http://localhost:9200}"
echo "1) Создание ILM policy"
curl -fsS -X PUT "$ES/_ilm/policy/volunteer-logs-policy" -H 'Content-Type: application/json' --data-binary "@$ROOT/src/elasticsearch/ilm-policy.json"
echo
echo "2) Создание index template"
curl -fsS -X PUT "$ES/_index_template/volunteer-logs-template" -H 'Content-Type: application/json' --data-binary "@$ROOT/src/elasticsearch/logs-template.json"
echo
echo "3) Создание первого индекса и write alias"
curl -fsS -X PUT "$ES/volunteer-logs-000001" -H 'Content-Type: application/json' -d '{"aliases":{"volunteer-logs":{"is_write_index":true}}}'
echo
echo "4) Загрузка записей через alias (bulk)"
"$ROOT/src/scripts/bulk-load.sh" volunteer-logs
echo
echo "5) Принудительный rollover для гарантированной демонстрации"
curl -fsS -X POST "$ES/volunteer-logs/_rollover?pretty" -H 'Content-Type: application/json' -d '{"conditions":{"max_docs":10}}'
echo
echo "6) Список индексов и alias"
curl -fsS "$ES/_cat/indices/volunteer-logs-*?v"
curl -fsS "$ES/_cat/aliases/volunteer-logs?v"
