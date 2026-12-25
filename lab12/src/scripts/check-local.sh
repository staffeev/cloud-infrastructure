#!/usr/bin/env bash
set -euo pipefail
N8N_PORT="${N8N_PORT:-5678}"
PROM_PORT="${PROMETHEUS_PORT:-9092}"
GRAFANA_PORT="${GRAFANA_PORT:-3012}"
for url in \
  "http://127.0.0.1:${N8N_PORT}/healthz/readiness" \
  "http://127.0.0.1:${PROM_PORT}/-/ready" \
  "http://127.0.0.1:${GRAFANA_PORT}/api/health"; do
  printf '%-55s ' "$url"
  curl -fsS "$url" >/dev/null && echo OK || echo FAIL
done
