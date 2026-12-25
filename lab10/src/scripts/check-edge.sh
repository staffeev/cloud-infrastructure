#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
curl_base=(curl --noproxy '*' -sS --max-time 10 --cacert runtime/tls/lab10.crt \
  --resolve gitlab.local:80:127.0.0.1 --resolve gitlab.local:443:127.0.0.1)

echo "HTTP -> HTTPS redirect:"
"${curl_base[@]}" -o /dev/null -w '%{http_code} %{redirect_url}\n' http://gitlab.local/users/sign_in
echo "Login page:"
"${curl_base[@]}" -o /dev/null -w '%{http_code}\n' https://gitlab.local/users/sign_in
echo "Admin endpoint from host (expected 403):"
"${curl_base[@]}" -o /dev/null -w '%{http_code}\n' https://gitlab.local/admin
echo "Rate limit burst (at least one 429 expected):"
for i in $(seq 1 12); do
  "${curl_base[@]}" -o /dev/null -w '%{http_code}\n' https://gitlab.local/users/sign_in &
done
wait || true
