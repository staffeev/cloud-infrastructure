#!/usr/bin/env bash
set -euo pipefail
ISSUER="http://keycloak.local:8081/realms/volunteer"
echo "[1/3] DNS from GitLab container"
docker exec lab10-gitlab getent hosts keycloak.local
echo "[2/3] OIDC discovery from GitLab container"
docker exec lab10-gitlab curl -fsS "$ISSUER/.well-known/openid-configuration" |
  python3 -c 'import json,sys; d=json.load(sys.stdin); print("issuer:",d["issuer"]); print("authorization_endpoint:",d["authorization_endpoint"]); print("token_endpoint:",d["token_endpoint"]); assert d["issuer"]=="http://keycloak.local:8081/realms/volunteer"'
echo "[3/3] GitLab OmniAuth callback configuration"
docker exec lab10-gitlab grep -F "https://gitlab.local/users/auth/openid_connect/callback" /etc/gitlab/gitlab.rb
echo "OIDC discovery and configured callback are consistent. Complete the browser login test manually."
