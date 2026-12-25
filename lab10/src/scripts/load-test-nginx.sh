#!/usr/bin/env bash
set -euo pipefail
URL="${1:-https://gitlab.local}"
echo "Generating short request burst against $URL (self-signed cert accepted)."
for n in $(seq 1 20); do
  (for i in $(seq 1 25); do curl -ksS -o /dev/null "$URL/" || true; done) &
done
wait
echo "Load burst complete. Open Grafana dashboard and Prometheus alerts."
