#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
CERT=src/nginx/certs/gitlab.local.crt
if [[ ! -s "$CERT" ]]; then
  echo "Generate TLS certificate first: ./src/scripts/generate-tls.sh"
  exit 1
fi
mkdir -p src/dind/certs
cp "$CERT" src/dind/certs/gitlab.local.crt
docker build -t lab10-dind:27 src/dind
rm -rf src/dind/certs
echo "Built lab10-dind:27 with the local GitLab CA trusted."
