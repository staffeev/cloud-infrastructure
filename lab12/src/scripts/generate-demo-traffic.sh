#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PORT="${N8N_PORT:-5678}"
REQUESTS_FILE="src/data/event_requests.json"
RUNTIME_DIR="src/runtime"

mkdir -p "$RUNTIME_DIR"

echo "=========================================="
echo " Генерация демонстрационной нагрузки"
echo "=========================================="

# Создаём четыре новые заявки на основе существующей.
# ID выбираются автоматически, существующие записи не изменяются.
mapfile -t IDS < <(python3 - <<'PY'
import json
from pathlib import Path

path = Path("src/data/event_requests.json")
data = json.loads(path.read_text(encoding="utf-8"))
requests = data["requests"]

runtime = Path("src/runtime")
runtime.mkdir(parents=True, exist_ok=True)

base = requests["REQ-2026-001"]

events = [
    ("Городской форум добровольцев", "Форум добровольцев"),
    ("Фестиваль городских инициатив", "Городские инициативы"),
    ("Экологическая акция", "Экоакция"),
    ("День открытых дверей волонтёрского центра", "День волонтёра"),
]

created = []

for title, short_name in events:
    number = 2
    while True:
        request_id = f"REQ-2026-{number:03d}"
        draft_path = runtime / f"{request_id}-staffing-draft.json"

        if request_id not in requests and not draft_path.exists():
            break

        number += 1

    request = json.loads(json.dumps(base, ensure_ascii=False))
    request["request_id"] = request_id
    request["organization"] = f"Организаторы: {title}"
    request["event_name"] = short_name
    request["location"] = f"Санкт-Петербург, площадка: {short_name}"
    request["expected_visitors"] = 100 + len(created) * 60
    request["notes"] = (
        "Демонстрационная заявка для проверки мониторинга "
        "автоматизации волонтёрской расстановки."
    )

    requests[request_id] = request
    created.append(request_id)

path.write_text(
    json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8"
)

for request_id in created:
    print(request_id)
PY
)

if [[ "${#IDS[@]}" -ne 4 ]]; then
    echo "Ошибка: не удалось создать четыре заявки."
    exit 1
fi

echo
echo "Созданы заявки:"
printf '  %s\n' "${IDS[@]}"

echo
echo "=========================================="
echo " Обработка заявок через n8n"
echo "=========================================="

for i in "${!IDS[@]}"; do
    id="${IDS[$i]}"

    echo
    echo "[$((i + 1))/4] Обработка $id"

    response="$(curl --fail-with-body --silent --show-error \
        -X POST "http://127.0.0.1:${PORT}/webhook/dobrye-ruki/staffing-request" \
        -H "Content-Type: application/json" \
        -d "{\"request_id\":\"${id}\"}")"

    echo "$response" | jq .

    status="$(echo "$response" | jq -r '.status // empty')"

    if [[ "$status" != "draft_pending_human_approval" ]]; then
        echo "Ошибка: заявка $id не получила ожидаемый статус."
        exit 1
    fi

    # Первую заявку утверждаем, вторую отклоняем.
    # Третью и четвёртую оставляем на проверку координатору.
    case "$i" in
        0)
            echo "Решение координатора: утверждение"
            bash src/scripts/send-review.sh \
                "$id" approve demo-coordinator \
                "Утверждено в рамках демонстрации"
            ;;
        1)
            echo "Решение координатора: отклонение"
            bash src/scripts/send-review.sh \
                "$id" reject demo-coordinator \
                "Отклонено в рамках демонстрации"
            ;;
        *)
            echo "Оставляем черновик в ожидании согласования."
            ;;
    esac
done

echo
echo "=========================================="
echo " Проверка обработки ошибки"
echo "=========================================="

# Подбираем ID, которого точно нет в CRM и среди черновиков.
ERROR_ID="$(python3 - <<'PY'
import json
from pathlib import Path

requests = json.loads(
    Path("src/data/event_requests.json").read_text(encoding="utf-8")
)["requests"]

runtime = Path("src/runtime")

for number in range(900, 1000):
    request_id = f"REQ-2026-{number:03d}"
    draft = runtime / f"{request_id}-staffing-draft.json"

    if request_id not in requests and not draft.exists():
        print(request_id)
        break
else:
    raise SystemExit("Не удалось подобрать свободный ID для теста ошибки.")
PY
)"

echo "Отправляем неизвестную заявку: $ERROR_ID"

curl --silent --show-error \
    -X POST "http://127.0.0.1:${PORT}/webhook/dobrye-ruki/staffing-request" \
    -H "Content-Type: application/json" \
    -d "{\"request_id\":\"${ERROR_ID}\"}" || true

echo
echo "=========================================="
echo " Генерация завершена"
echo "=========================================="

echo
echo "Новые заявки:"
printf '  %s\n' "${IDS[@]}"

echo
echo "Ожидают согласования:"
printf '  %s\n' "${IDS[2]}" "${IDS[3]}"

echo
echo "Утверждена: ${IDS[0]}"
echo "Отклонена:  ${IDS[1]}"
echo "Тест ошибки: ${ERROR_ID}"

echo
echo "Файлы черновиков:"
for id in "${IDS[@]}"; do
    if [[ -f "$RUNTIME_DIR/${id}-staffing-draft.json" ]]; then
        jq -r '"  " + .request_id + ": " + .status' \
            "$RUNTIME_DIR/${id}-staffing-draft.json"
    fi
done
