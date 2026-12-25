#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
for dep in kind kubectl docker; do command -v "$dep" >/dev/null || { echo "Не найдена команда: $dep" >&2; exit 1; }; done

mkdir -p runtime/kind
if ! kind get clusters | grep -Fx lab10 >/dev/null; then
  kind create cluster --name lab10 --config src/runners/kind.yml \
    --kubeconfig runtime/kind/host.kubeconfig --wait 180s
fi
kind get kubeconfig --name lab10 > runtime/kind/host.kubeconfig
kind get kubeconfig --name lab10 --internal > runtime/kind/internal.kubeconfig
chmod 600 runtime/kind/*.kubeconfig

edge_network=dobroe-ruki-lab10-kind-edge
if ! docker network inspect "$edge_network" >/dev/null 2>&1; then
  docker network create --internal --subnet 172.29.111.0/24 "$edge_network" >/dev/null
fi
if [[ -z "$(docker inspect --format '{{with index .NetworkSettings.Networks "dobroe-ruki-lab10-kind-edge"}}{{.IPAddress}}{{end}}' lab10-control-plane 2>/dev/null || true)" ]]; then
  docker network connect --ip 172.29.111.3 "$edge_network" lab10-control-plane
fi

compose=(docker compose -f docker-compose.yml -f docker-compose.kind.yml)
"${compose[@]}" up -d nginx
"${compose[@]}" up -d keycloak gitlab grafana prometheus nginx-exporter

kube=(kubectl --kubeconfig runtime/kind/host.kubeconfig)
"${kube[@]}" apply -f src/runners/kind-gitlab.yml
nginx_id=$("${compose[@]}" ps -q nginx)
nginx_ip=$(docker inspect --format '{{(index .NetworkSettings.Networks "dobroe-ruki-lab10-kind-edge").IPAddress}}' "$nginx_id")
"${kube[@]}" apply -f - <<YAML
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: gitlab-edge
  namespace: lab10-ci
  labels:
    kubernetes.io/service-name: gitlab-edge
    endpointslice.kubernetes.io/managed-by: dobroe-ruki-lab10
addressType: IPv4
ports:
  - name: https
    port: 443
    protocol: TCP
endpoints:
  - addresses: ["$nginx_ip"]
    conditions:
      ready: true
YAML
"${kube[@]}" get nodes
echo "kind готов. Для runner-dynamic используется runtime/kind/internal.kubeconfig."
