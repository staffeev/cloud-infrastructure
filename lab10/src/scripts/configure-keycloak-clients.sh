#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
[[ -f .env ]] || { echo ".env missing"; exit 1; }
set -a; source .env; set +a
KC=(docker exec lab10-keycloak /opt/keycloak/bin/kcadm.sh)
"${KC[@]}" config credentials \
  --server http://localhost:8081 \
  --realm master \
  --user "$KEYCLOAK_ADMIN_USER" \
  --password "$KEYCLOAK_ADMIN_PASSWORD" >/dev/null

client_id() {
  "${KC[@]}" get clients -r volunteer -q "clientId=$1" |
    python3 -c 'import json,sys; a=json.load(sys.stdin); print(a[0]["id"] if a else "")'
}
GITLAB_ID="$(client_id gitlab)"
GRAFANA_ID="$(client_id grafana)"
[[ -n "$GITLAB_ID" ]] || { echo "Keycloak client 'gitlab' not found; inspect realm import."; exit 1; }
[[ -n "$GRAFANA_ID" ]] || { echo "Keycloak client 'grafana' not found; inspect realm import."; exit 1; }

"${KC[@]}" update "clients/$GITLAB_ID" -r volunteer \
  -s "secret=$KEYCLOAK_GITLAB_CLIENT_SECRET" \
  -s 'clientId=gitlab' -s 'publicClient=false' -s 'standardFlowEnabled=true' \
  -s 'redirectUris=["https://gitlab.local/users/auth/openid_connect/callback"]' \
  -s 'webOrigins=["https://gitlab.local"]' \
  -s 'attributes={"pkce.code.challenge.method":"S256"}' >/dev/null

"${KC[@]}" update "clients/$GRAFANA_ID" -r volunteer \
  -s "secret=$KEYCLOAK_GRAFANA_CLIENT_SECRET" \
  -s 'clientId=grafana' -s 'publicClient=false' -s 'standardFlowEnabled=true' \
  -s 'redirectUris=["http://localhost:3000/login/generic_oauth"]' \
  -s 'webOrigins=["http://localhost:3000"]' \
  -s 'attributes={}' >/dev/null

"${KC[@]}" set-password -r volunteer --username "$KEYCLOAK_TEST_USER" \
  --new-password "$KEYCLOAK_TEST_PASSWORD" >/dev/null
if ! "${KC[@]}" get roles/grafana-admin -r volunteer >/dev/null 2>&1; then
  "${KC[@]}" create roles -r volunteer -s name=grafana-admin >/dev/null
fi
"${KC[@]}" add-roles -r volunteer --uusername "$KEYCLOAK_TEST_USER" \
  --rolename grafana-admin >/dev/null 2>&1 || true
echo "Keycloak OIDC clients, Grafana role and test-user password synchronized with .env."
