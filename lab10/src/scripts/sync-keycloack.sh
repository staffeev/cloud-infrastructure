#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

[[ -f .env ]] || {
    echo "ERROR: .env missing"
    exit 1
}

set -a
source .env
set +a

: "${KEYCLOAK_ADMIN_USERNAME:?Missing KEYCLOAK_ADMIN_USERNAME}"
: "${KEYCLOAK_ADMIN_PASSWORD:?Missing KEYCLOAK_ADMIN_PASSWORD}"
: "${GITLAB_OIDC_SECRET:?Missing GITLAB_OIDC_SECRET}"
: "${GRAFANA_OIDC_SECRET:?Missing GRAFANA_OIDC_SECRET}"
: "${KEYCLOAK_VOLUNTEER_USERNAME:?Missing KEYCLOAK_VOLUNTEER_USERNAME}"
: "${KEYCLOAK_VOLUNTEER_PASSWORD:?Missing KEYCLOAK_VOLUNTEER_PASSWORD}"

KC=(docker compose exec -T keycloak /opt/keycloak/bin/kcadm.sh)

echo "=== Waiting for Keycloak ==="

for i in $(seq 1 60); do
    if docker compose exec -T keycloak \
        /opt/keycloak/bin/kcadm.sh config credentials \
        --server http://localhost:8080 \
        --realm master \
        --user "$KEYCLOAK_ADMIN_USERNAME" \
        --password "$KEYCLOAK_ADMIN_PASSWORD" >/dev/null 2>&1; then
        break
    fi

    sleep 5
done

"${KC[@]}" config credentials \
    --server http://localhost:8080 \
    --realm master \
    --user "$KEYCLOAK_ADMIN_USERNAME" \
    --password "$KEYCLOAK_ADMIN_PASSWORD" >/dev/null

echo "=== Synchronizing OIDC clients ==="

client_id() {
    "${KC[@]}" get clients -r volunteer -q "clientId=$1" |
        python3 -c '
import json,sys
a=json.load(sys.stdin)
print(a[0]["id"] if a else "")
'
}

GITLAB_ID="$(client_id gitlab)"
GRAFANA_ID="$(client_id grafana)"

[[ -n "$GITLAB_ID" ]] || {
    echo "ERROR: GitLab client not found in realm volunteer"
    exit 1
}

[[ -n "$GRAFANA_ID" ]] || {
    echo "ERROR: Grafana client not found in realm volunteer"
    exit 1
}

"${KC[@]}" update "clients/$GITLAB_ID" -r volunteer \
    -s "secret=$GITLAB_OIDC_SECRET" \
    -s 'clientId=gitlab' \
    -s 'publicClient=false' \
    -s 'standardFlowEnabled=true' \
    -s 'redirectUris=["https://gitlab.local/users/auth/openid_connect/callback"]' \
    -s 'webOrigins=["https://gitlab.local"]' \
    -s 'attributes={"pkce.code.challenge.method":"S256"}' >/dev/null

"${KC[@]}" update "clients/$GRAFANA_ID" -r volunteer \
    -s "secret=$GRAFANA_OIDC_SECRET" \
    -s 'clientId=grafana' \
    -s 'publicClient=false' \
    -s 'standardFlowEnabled=true' \
    -s 'redirectUris=["https://grafana.local/login/generic_oauth"]' \
    -s 'webOrigins=["https://grafana.local"]' \
    -s 'attributes={}' >/dev/null

echo "=== Synchronizing volunteer user ==="

"${KC[@]}" set-password \
    -r volunteer \
    --username "$KEYCLOAK_VOLUNTEER_USERNAME" \
    --new-password "$KEYCLOAK_VOLUNTEER_PASSWORD" >/dev/null

echo "=== Synchronizing Grafana role ==="

if ! "${KC[@]}" get roles/grafana-admin -r volunteer >/dev/null 2>&1; then
    "${KC[@]}" create roles -r volunteer -s name=grafana-admin >/dev/null
fi

"${KC[@]}" add-roles \
    -r volunteer \
    --uusername "$KEYCLOAK_VOLUNTEER_USERNAME" \
    --rolename grafana-admin >/dev/null 2>&1 || true

echo "=== Keycloak synchronization completed ==="