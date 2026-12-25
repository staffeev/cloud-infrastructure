#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ES="${ES_URL:-http://localhost:9200}"
DATA="$ROOT/src/data/volunteer-logs.json"
INDEX="${1:-volunteer-logs}"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
while IFS= read -r line; do
  printf '{"index":{}}\n%s\n' "$line" >> "$tmp"
done < "$DATA"
curl -fsS -H 'Content-Type: application/x-ndjson' -X POST "$ES/$INDEX/_bulk?refresh=true" --data-binary "@$tmp" | python3 -m json.tool
