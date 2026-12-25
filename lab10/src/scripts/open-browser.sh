#!/usr/bin/env bash
set -euo pipefail
for host in gitlab.local registry.local keycloak.local grafana.local; do
  if ! grep -qE "^[[:space:]]*127\.0\.0\.1[[:space:]].*\b${host}\b" /etc/hosts; then
    echo "В /etc/hosts отсутствует $host. Добавь строку: 127.0.0.1 gitlab.local registry.local keycloak.local grafana.local" >&2
    exit 1
  fi
done
xdg-open https://gitlab.local
