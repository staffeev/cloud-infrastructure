#!/bin/bash
set -euo pipefail
CONFIG=/etc/gitlab-runner/config.toml
if [[ -z "${STATIC_RUNNER_TOKEN:-}" ]]; then
  echo "STATIC_RUNNER_TOKEN is empty. Create a project runner in GitLab with tag static,docker and set the token in .env."
  sleep infinity
fi
if [[ ! -s "$CONFIG" ]] || ! grep -q 'token = ' "$CONFIG"; then
  gitlab-runner register --non-interactive \
    --url "https://gitlab.local" \
    --tls-ca-file "/etc/gitlab-runner/certs/gitlab.local.crt" \
    --token "$STATIC_RUNNER_TOKEN" \
    --name "lab10-static-docker" \
    --executor "docker" \
    --docker-image "docker:27-cli" \
    --docker-volumes "/certs/client" \
    --docker-privileged="true" \
    --docker-network-mode "lab10_net" \
    --tag-list "static,docker" \
    --run-untagged="false" \
    --locked="false"
fi
exec gitlab-runner run --working-directory=/home/gitlab-runner --config "$CONFIG"
