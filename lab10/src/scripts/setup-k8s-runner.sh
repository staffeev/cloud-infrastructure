#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
if [[ ! -f .env ]]; then echo "Run src/scripts/init-secrets.sh first"; exit 1; fi
set -a; source .env; set +a
if [[ -z "${K8S_RUNNER_TOKEN:-}" ]]; then
  echo "Set K8S_RUNNER_TOKEN in .env after creating a GitLab project runner tagged dynamic,k8s."
  exit 1
fi
command -v k3d >/dev/null || { echo "Install k3d first (see README)."; exit 1; }
command -v kubectl >/dev/null || { echo "Install kubectl first."; exit 1; }
docker network inspect lab10_net >/dev/null 2>&1 || { echo "Start docker compose first; network lab10_net is missing."; exit 1; }
if ! k3d cluster list | grep -q '^lab10 '; then
  k3d cluster create lab10 --agents 2 --network lab10_net --wait
fi
kubectl config use-context k3d-lab10
kubectl apply -f src/k8s/runner-rbac.yaml
sed "s|__K8S_RUNNER_TOKEN__|${K8S_RUNNER_TOKEN}|g" src/k8s/runner-config.toml.template > /tmp/lab10-runner-config.toml
kubectl -n lab10-ci create secret generic runner-config \
  --from-file=config.toml=/tmp/lab10-runner-config.toml \
  --from-file=ca.crt=src/nginx/certs/gitlab.local.crt \
  --dry-run=client -o yaml | kubectl apply -f -
rm -f /tmp/lab10-runner-config.toml
kubectl apply -f src/k8s/runner-deployment.yaml
kubectl -n lab10-ci rollout status deployment/gitlab-runner-dynamic --timeout=180s
echo "Kubernetes executor is deployed. Job pods will appear in namespace lab10-ci."
