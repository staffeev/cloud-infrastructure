#!/usr/bin/env bash

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

N8N_URL="${N8N_URL:-http://localhost:5678}"
REQUEST_ID="${REQUEST_ID:-REQ-2026-001}"
REPEATS="${REPEATS:-3}"

SUCCESS=0
ERRORS=0

echo "=========================================="
echo " Добрые руки — генератор демо-нагрузки"
echo "=========================================="
echo "n8n: $N8N_URL"
echo "Заявка: $REQUEST_ID"
echo "Повторов: $REPEATS"
echo

# Универсальный HTTP-запрос с выводом статуса.
request() {
    local description="$1"
    local method="$2"
    local url="$3"
    local body="${4:-}"

    echo ">>> $description"

    if [[ -n "$body" ]]; then
        response=$(curl -sS --max-time 90 \
            -X "$method" "$url" \
            -H "Content-Type: application/json" \
            -d "$body" \
            -w "\nHTTP_STATUS:%{http_code}" 2>&1) || true
    else
        response=$(curl -sS --max-time 90 \
            -X "$method" "$url" \
            -w "\nHTTP_STATUS:%{http_code}" 2>&1) || true
    fi

    status=$(echo "$response" | sed -n 's/.*HTTP_STATUS://p' | tail -1)

    if [[ -z "$status" ]]; then
        echo "Ошибка соединения:"
        echo "$response"
        ((ERRORS+=1))
    else
        echo "HTTP $status"
        echo "$response" | sed '/HTTP_STATUS:/d' | head -c 500
        echo

        if [[ "$status" =~ ^2 ]]; then
            ((SUCCESS+=1))
        else
            ((ERRORS+=1))
        fi
    fi

    echo
    sleep 2
}

# 1. Просмотр существующего черновика.
for i in $(seq 1 "$REPEATS"); do
    request \
        "Просмотр черновика №$i" \
        GET \
        "$N8N_URL/webhook/dobrye-ruki-approval-preview?request_id=$REQUEST_ID"
done

# 2. Проверка обработки некорректного запроса на просмотр.
request \
    "Просмотр без request_id" \
    GET \
    "$N8N_URL/webhook/dobrye-ruki-approval-preview"

# 3. Проверка валидации решения координатора.
request \
    "Некорректное решение координатора" \
    POST \
    "$N8N_URL/webhook/dobrye-ruki-approval-review" \
    '{"request_id":"REQ-2026-001","decision":"maybe","reviewer":"demo-tester","comment":"Тест проверки валидации"}'

# 4. Ошибки при обработке несуществующей заявки.
echo ">>> Тестирование ошибок Agent / MCP"

for i in $(seq 1 "$REPEATS"); do
    echo "Ошибка обработки №$i"

    if bash src/scripts/send-failing-request.sh; then
        echo "Запрос завершился без ошибки (проверь сценарий)."
    else
        echo "Ожидаемая ошибка тестового сценария."
    fi

    echo
    sleep 3
done

echo "=========================================="
echo " Результаты генерации нагрузки"
echo "=========================================="
echo "Успешных HTTP-запросов: $SUCCESS"
echo "Неуспешных HTTP-запросов: $ERRORS"
echo
echo "Проверь Grafana: http://localhost:3012"
echo "Период: Last 30 minutes"
echo "=========================================="
