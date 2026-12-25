#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
kind_args=()
case "${1:-}" in
  static) executor=docker; concurrent=1; service=runner-static ;;
  dynamic) executor=kubernetes; concurrent=3; service=runner-dynamic
    [[ -s runtime/kind/internal.kubeconfig ]] || { echo "Сначала src/scripts/setup-kind.sh" >&2; exit 1; }
    kind_args=(-f docker-compose.kind.yml) ;;
  *) echo "Использование: src/scripts/register-runner.sh static|dynamic" >&2; exit 1 ;;
esac

read -rsp "Вставь runner authentication token (glrt-...) из GitLab: " CI_SERVER_TOKEN
echo
[[ "$CI_SERVER_TOKEN" == glrt-* ]] || { echo "Ожидался токен glrt-..." >&2; exit 1; }
export CI_SERVER_TOKEN
docker compose -f docker-compose.yml "${kind_args[@]}" run --rm --no-deps \
  -e CI_SERVER_TOKEN --entrypoint /bin/sh "$service" -eu -c '
    cfg=/etc/gitlab-runner/config.toml
    if [ -s "$cfg" ] && grep -q "^\[\[runners\]\]" "$cfg"; then
      echo "Runner уже зарегистрирован."
    else
      umask 077
      printf "concurrent = %s\ncheck_interval = 2\n" "$2" > "$cfg"
      if [ "$1" = "docker" ]; then
        gitlab-runner register --config "$cfg" --non-interactive \
          --url https://gitlab.local/ --token "$CI_SERVER_TOKEN" \
          --name "$3" --executor "$1" \
          --docker-privileged \
          --template-config /runner-template.toml \
          --tls-ca-file /lab10.crt
      else
        gitlab-runner register --config "$cfg" --non-interactive \
          --url https://gitlab.local/ --token "$CI_SERVER_TOKEN" \
          --name "$3" --executor "$1" \
          --template-config /runner-template.toml \
          --tls-ca-file /lab10.crt
      fi
    fi
    gitlab-runner verify --config "$cfg"
  ' sh "$executor" "$concurrent" "dobrye-ruki-$1"
unset CI_SERVER_TOKEN
docker compose -f docker-compose.yml "${kind_args[@]}" up -d "$service"
