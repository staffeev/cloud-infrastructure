#!/usr/bin/env bash
set -euo pipefail
ES="${ES_URL:-http://localhost:9200}"
echo "== Full text: мероприятие =="
curl -fsS -X GET "$ES/volunteer-logs/_search?pretty" -H 'Content-Type: application/json' -d '{"query":{"match":{"message":"мероприятие"}}}'
echo
echo "== ERROR within last 30 days =="
curl -fsS -X GET "$ES/volunteer-logs/_search?pretty" -H 'Content-Type: application/json' -d '{"query":{"bool":{"filter":[{"term":{"level":"ERROR"}},{"range":{"timestamp":{"gte":"now-30d","lte":"now"}}}]}}}'
echo
echo "== Trace ID tr-001-volunteer =="
curl -fsS -X GET "$ES/volunteer-logs/_search?pretty" -H 'Content-Type: application/json' -d '{"query":{"term":{"trace_id":"tr-001-volunteer"}}}'
echo
echo "== Aggregation by level =="
curl -fsS -X GET "$ES/volunteer-logs/_search?pretty" -H 'Content-Type: application/json' -d '{"size":0,"aggs":{"logs_by_level":{"terms":{"field":"level"}}}}'
