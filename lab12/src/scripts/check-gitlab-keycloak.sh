#!/usr/bin/env bash
# Read-only preflight for an existing GitLab + Keycloak deployment.
# It checks endpoints and OIDC discovery only; interactive SSO must be tested in a browser.
set -euo pipefail
: "${GITLAB_URL:?Set GITLAB_URL to the existing GitLab base URL}"
: "${KEYCLOAK_URL:?Set KEYCLOAK_URL to the Keycloak base URL}"
KEYCLOAK_REALM="${KEYCLOAK_REALM:-volunteer}"
GITLAB_URL="${GITLAB_URL%/}"
KEYCLOAK_URL="${KEYCLOAK_URL%/}"
DISCOVERY="${KEYCLOAK_URL}/realms/${KEYCLOAK_REALM}/.well-known/openid-configuration"

echo "[1/3] GitLab availability: ${GITLAB_URL}/users/sign_in"
curl -fsS -o /dev/null -w "HTTP %{http_code}\n" "${GITLAB_URL}/users/sign_in"

echo "[2/3] Keycloak OIDC discovery: ${DISCOVERY}"
DOC="$(curl -fsS "$DISCOVERY")"
python -c 'import json,sys; d=json.load(sys.stdin); print("issuer:",d.get("issuer","MISSING")); print("authorization_endpoint:",d.get("authorization_endpoint","MISSING")); print("token_endpoint:",d.get("token_endpoint","MISSING")); assert d.get("issuer") and d.get("authorization_endpoint") and d.get("token_endpoint")' <<<"$DOC"

echo "[3/3] Manual browser check required:"
echo "Open ${GITLAB_URL}, choose the configured Keycloak sign-in option, authenticate,"
echo "and confirm GitLab returns to the logged-in page without redirect_uri/issuer errors."
echo "This script does not read or change GitLab/Keycloak secrets or configuration."
