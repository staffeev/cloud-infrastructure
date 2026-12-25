#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CERT_DIR="$ROOT/src/nginx/certs"
mkdir -p "$CERT_DIR"
if [[ -s "$CERT_DIR/gitlab.local.crt" && -s "$CERT_DIR/gitlab.local.key" ]]; then
  echo "TLS certificate already exists; keeping it."
  exit 0
fi
openssl req -x509 -nodes -newkey rsa:3072 -sha256 -days 825 \
  -keyout "$CERT_DIR/gitlab.local.key" \
  -out "$CERT_DIR/gitlab.local.crt" \
  -subj "/CN=gitlab.local" \
  -addext "subjectAltName=DNS:gitlab.local,IP:127.0.0.1"
chmod 600 "$CERT_DIR/gitlab.local.key"
echo "Self-signed certificate created in src/nginx/certs/."
