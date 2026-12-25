#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
docker compose --env-file .env config -q
docker compose --env-file .env -f docker-compose.yml -f docker-compose.runners.yml config -q
echo "Compose configuration is valid."
