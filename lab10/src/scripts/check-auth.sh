#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

cert=runtime/tls/lab10.crt

echo "1) Keycloak discovery metadata"

curl --noproxy '*' --cacert "$cert" \
  --resolve keycloak.local:443:127.0.0.1 \
  -fsS https://keycloak.local/realms/volunteer/.well-known/openid-configuration |
  python3 -c '
import json, sys
d = json.load(sys.stdin)
print("issuer:", d["issuer"])
print("authorization_endpoint:", d["authorization_endpoint"])
print("token_endpoint:", d["token_endpoint"])
'

echo
echo "2) GitLab health (inside container)"

docker compose exec -T gitlab \
  curl --noproxy '*' -fsS http://127.0.0.1/-/health

echo
echo
echo "3) GitLab availability through Nginx"

curl --noproxy '*' --cacert "$cert" \
  --resolve gitlab.local:443:127.0.0.1 \
  -fsS -o /dev/null \
  -w 'GitLab HTTP status: %{http_code}\n' \
  https://gitlab.local/users/sign_in

echo
echo "4) GitLab OIDC callback URL:"
echo "https://gitlab.local/users/auth/openid_connect/callback"

echo
echo "5) Grafana OAuth callback URL:"
echo "https://grafana.local/login/generic_oauth"

echo
echo "Checks completed."