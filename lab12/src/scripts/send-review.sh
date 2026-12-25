#!/usr/bin/env bash
set -euo pipefail
PORT="${N8N_PORT:-5678}"
REQUEST_ID="${1:-REQ-2026-001}"
DECISION="${2:-approve}"
REVIEWER="${3:-demo-coordinator}"
COMMENT="${4:-Проверено в рамках демонстрации лабораторной работы}"
curl --fail-with-body --silent --show-error \
  -X POST "http://127.0.0.1:${PORT}/webhook/dobrye-ruki-approval-review" \
  -H "Content-Type: application/json" \
  -d "$(python3 -c 'import json,sys; print(json.dumps(dict(request_id=sys.argv[1],decision=sys.argv[2],reviewer=sys.argv[3],comment=sys.argv[4])))' "$REQUEST_ID" "$DECISION" "$REVIEWER" "$COMMENT")"
printf '\n'
