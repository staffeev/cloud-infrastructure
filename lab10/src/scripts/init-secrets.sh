#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
[[ -f .env ]] || cp .env.example .env
chmod 600 .env
secret() { openssl rand -hex 24; }
set_env() {
  local key="$1" value="$2"
  if grep -q "^${key}=" .env; then
    sed -i "s|^${key}=.*|${key}=${value}|" .env
  else
    printf '%s=%s\n' "$key" "$value" >> .env
  fi
}
ensure_secret() {
  local key="$1"
  local current
  current="$(grep -E "^${key}=" .env | tail -n1 | cut -d= -f2- || true)"
  [[ -n "$current" ]] || set_env "$key" "$(secret)"
}
ensure_default() {
  local key="$1" value="$2"
  grep -q "^${key}=" .env || set_env "$key" "$value"
}
ensure_default KEYCLOAK_ADMIN_USER kcadmin
ensure_default KEYCLOAK_TEST_USER volunteer
ensure_default GRAFANA_ADMIN_USER localadmin
ensure_default GITLAB_SSH_PORT 2222
ensure_secret GITLAB_ROOT_PASSWORD
ensure_secret KEYCLOAK_ADMIN_PASSWORD
ensure_secret KEYCLOAK_TEST_PASSWORD
ensure_secret KEYCLOAK_GITLAB_CLIENT_SECRET
ensure_secret KEYCLOAK_GRAFANA_CLIENT_SECRET
ensure_secret GRAFANA_ADMIN_PASSWORD
echo "Secrets are present in .env (existing non-empty values were preserved). File permissions: 0600."
echo "Test login: user=$(grep '^KEYCLOAK_TEST_USER=' .env | cut -d= -f2-); password is stored locally in .env."
