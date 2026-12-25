#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."
umask 077

ENV_FILE=".env"
EXAMPLE_FILE=".env.example"

mkdir -p runtime/tls runtime/keycloak

if [[ ! -f "$EXAMPLE_FILE" ]]; then
    echo "Ошибка: файл $EXAMPLE_FILE не найден."
    exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
    cp "$EXAMPLE_FILE" "$ENV_FILE"
    echo "Создан .env на основе .env.example."
fi

chmod 600 "$ENV_FILE"

# Дополнение .env значениями из .env.example.
# Существующие непустые значения не перезаписываются.
python3 <<'PY'
from pathlib import Path
import secrets

env_path = Path(".env")
example_path = Path(".env.example")

secret_keys = {
    "GITLAB_OIDC_SECRET",
    "GRAFANA_OIDC_SECRET",
}

def parse_env(path):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()

        if key:
            result[key] = value.strip()

    return result

current = parse_env(env_path)
example = parse_env(example_path)

lines = env_path.read_text(encoding="utf-8").splitlines()
updated = []
seen = set()

for line in lines:
    stripped = line.strip()

    if not stripped or stripped.startswith("#") or "=" not in line:
        updated.append(line)
        continue

    key, old_value = line.split("=", 1)
    key = key.strip()

    if key not in example:
        updated.append(line)
        continue

    value = old_value.strip()

    if not value:
        value = example[key]

    if not value and key in secret_keys:
        value = secrets.token_hex(24)

    updated.append(f"{key}={value}")
    seen.add(key)

for key, value in example.items():
    if key in seen:
        continue

    if not value and key in secret_keys:
        value = secrets.token_hex(24)

    updated.append(f"{key}={value}")

env_path.write_text("\n".join(updated) + "\n", encoding="utf-8")
PY

chmod 600 "$ENV_FILE"

# Загружаем переменные окружения.
set -a
source "$ENV_FILE"
set +a

# Проверка обязательных переменных.
REQUIRED_KEYS=(
    HTTP_PORT
    HTTPS_PORT
    PROMETHEUS_PORT

    KEYCLOAK_ADMIN_USERNAME
    KEYCLOAK_ADMIN_PASSWORD
    KEYCLOAK_VOLUNTEER_USERNAME
    KEYCLOAK_VOLUNTEER_PASSWORD

    GITLAB_ROOT_USERNAME
    GITLAB_ROOT_PASSWORD
    GITLAB_OIDC_SECRET

    GRAFANA_ADMIN_USERNAME
    GRAFANA_ADMIN_PASSWORD
    GRAFANA_OIDC_SECRET
)

for key in "${REQUIRED_KEYS[@]}"; do
    if [[ -z "${!key:-}" ]]; then
        echo "Ошибка: обязательная переменная $key не задана."
        exit 1
    fi
done

# GitLab использует фиксированное имя встроенного администратора root.
if [[ "$GITLAB_ROOT_USERNAME" != "root" ]]; then
    echo "Ошибка: GITLAB_ROOT_USERNAME должен иметь значение root."
    exit 1
fi

# Генерация TLS-сертификата для локальных доменов.
if [[ ! -s runtime/tls/lab10.key || ! -s runtime/tls/lab10.crt ]]; then
    openssl req -x509 -sha256 -days 365 -newkey rsa:3072 -nodes \
        -keyout runtime/tls/lab10.key \
        -out runtime/tls/lab10.crt \
        -subj "/CN=Dobrye Ruki Lab 10 CA" \
        -addext "subjectAltName=DNS:gitlab.local,DNS:registry.local,DNS:keycloak.local,DNS:grafana.local" \
        -addext "basicConstraints=critical,CA:TRUE" \
        -addext "keyUsage=critical,digitalSignature,keyEncipherment,keyCertSign" \
        -addext "extendedKeyUsage=serverAuth"

    chmod 600 runtime/tls/lab10.key
    chmod 644 runtime/tls/lab10.crt

    echo "Создан TLS-сертификат."
else
    echo "TLS-сертификат уже существует — пропускаю генерацию."
fi

# Формирование realm JSON с реальными значениями из .env.
# Keycloak не выполняет подстановку переменных окружения внутри JSON-файла.
python3 <<'PY'
import json
import os
from pathlib import Path

source = Path("src/keycloak/volunteer-realm.json")
destination = Path("runtime/keycloak/volunteer-realm.json")

with source.open(encoding="utf-8") as file:
    realm = json.load(file)

variables = {
    "${GITLAB_OIDC_SECRET}": os.environ["GITLAB_OIDC_SECRET"],
    "${GRAFANA_OIDC_SECRET}": os.environ["GRAFANA_OIDC_SECRET"],
    "${KEYCLOAK_VOLUNTEER_USERNAME}": os.environ["KEYCLOAK_VOLUNTEER_USERNAME"],
    "${KEYCLOAK_VOLUNTEER_PASSWORD}": os.environ["KEYCLOAK_VOLUNTEER_PASSWORD"],
}

def substitute(value):
    if isinstance(value, dict):
        return {
            key: substitute(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [substitute(item) for item in value]

    if isinstance(value, str):
        for placeholder, actual in variables.items():
            value = value.replace(placeholder, actual)

    return value

realm = substitute(realm)

with destination.open("w", encoding="utf-8") as file:
    json.dump(realm, file, ensure_ascii=False, indent=2)
    file.write("\n")

destination.chmod(0o600)

print("Конфигурация Keycloak сформирована.")
PY

echo
echo "=========================================="
echo "Инициализация завершена."
echo "=========================================="
echo "Конфигурация: .env"
echo "Шаблон:       .env.example"
echo "Сертификат:   runtime/tls/"
echo "Realm:        runtime/keycloak/volunteer-realm.json"
echo
echo "Локальные домены:"
echo "  GitLab:    https://gitlab.local"
echo "  Registry:  https://registry.local"
echo "  Keycloak:  https://keycloak.local"
echo "  Grafana:   https://grafana.local"
echo
echo "Учётные данные находятся в .env"