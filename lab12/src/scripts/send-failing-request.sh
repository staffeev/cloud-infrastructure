#!/usr/bin/env bash
set -euo pipefail
PORT="${N8N_PORT:-5678}"
# Correct format but intentionally unknown request ID: tests error handling.
curl --silent --show-error \
  -X POST "http://127.0.0.1:${PORT}/webhook/dobrye-ruki/staffing-request" \
  -H "Content-Type: application/json" \
  -d '{"request_id":"REQ-2026-999"}' || true
printf '\n'
