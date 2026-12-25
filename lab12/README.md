# Лабораторная работа № 12 — Автоматизация расстановки волонтёров «Добрые руки»

Выполнил: Стафеев Иван Алексеевич, K3421

Полный [отчёт](report.md) по лабораторной работе № 12.

## 1. Кейс и назначение автоматизации

Объект автоматизации — процесс подготовки расстановки волонтёров CRM-системы ИТМО «Добрые руки». Решение помогает координаторам волонтёрского центра: вручную им приходится изучать заявку мероприятия, сопоставлять роли и требуемые навыки с доступностью и ограничениями волонтёров, проверять отсутствие пересечений по сменам и фиксировать нехватку людей.

После поступления заявки n8n проверяет её идентификатор и передаёт его AI-агенту. Агент через два MCP-сервера получает данные CRM и правила центра, формирует проект распределения с помощью языковой модели, проверяет результат программно и сохраняет его как черновик. Координатор просматривает черновик и отдельно утверждает или отклоняет его. AI не назначает волонтёров окончательно и не отправляет им сообщения.

## 2. Компоненты стенда

Стенд запускается через Docker Compose. Внешние зависимости заменены локальными демонстрационными данными и MCP-серверами.

| Компонент | Назначение | Адрес / параметры |
|---|---|---|
| n8n 3.5.6 | Оркестрация трёх workflow и webhook-триггеры | `http://localhost:5678` |
| AI Agent (FastAPI) | Вызов LLM, MCP-инструментов, проверка и сохранение черновиков | внутренний порт `8095` |
| `crm-mcp` | Мок CRM: заявки, кандидаты, черновики и решения координатора | MCP Streamable HTTP, `:8000` |
| `knowledge-mcp` | MCP-сервер правил расстановки (read-only) | MCP Streamable HTTP, `:8000` |
| FreeLLMAPI | OpenAI-совместимый API языковой модели | хост, порт `3001` |
| Prometheus 3.5.0 | Сбор метрик n8n и AI-агента | `http://localhost:9092` |
| Grafana 12.3.0 | Дашборд автоматизации | `http://localhost:3012` |

Основная конфигурация — [docker-compose.yml](docker-compose.yml), параметры окружения — [.env.example](.env.example). MCP-серверы и агент собираются из [src/mcp_servers](src/mcp_servers/) и [src/agent](src/agent/).

## 3. Запуск

### Требования

- Docker Engine и Docker Compose v2;
- Python 3 для вспомогательных скриптов;
- запущенный на хосте FreeLLMAPI с OpenAI-совместимым endpoint на порту `3001`;
- API-ключ и доступная модель, совместимая с используемым endpoint.

### Настройка

Создать локальный `.env` на основе шаблона:

```bash
cp .env.example .env
```

Проверить `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` и при необходимости `FREELLMAPI_HOST` / `FREELLMAPI_PORT`. Внутри контейнера `localhost` указывает на сам контейнер, поэтому для FreeLLMAPI на хосте используется `host.docker.internal` (в Compose настроен `host-gateway`). Не добавлять `.env` в Git: он содержит секрет API.

### Запуск контейнеров

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Проверить доступность сервисов:

```bash
bash src/scripts/check-local.sh
```

Открыть n8n: `http://localhost:5678`. При первом запуске создать owner account. Импортировать JSON workflow из `src/n8n-workflows/` и опубликовать их в n8n:

- [01-staffing-request.json](src/n8n-workflows/01-staffing-request.json);
- [02-draft-approval.json](src/n8n-workflows/02-draft-approval.json);
- [03-error-monitoring.json](src/n8n-workflows/03-error-monitoring.json).

Для workflow 01 и 02 в настройках выбран workflow обработки ошибок 03. После импорта проверить, что webhook-адреса доступны.

### Демонстрация основного сценария

```bash
bash src/scripts/send-demo-request.sh
cat src/runtime/REQ-2026-001-staffing-draft.json
```

Скрипт отправляет `POST /webhook/dobrye-ruki/staffing-request` с `request_id=REQ-2026-001`. В ответе ожидается статус `draft_pending_human_approval`, а JSON-черновик сохраняется в `src/runtime/`.

Просмотр черновика через workflow 02:

```bash
curl "http://localhost:5678/webhook/dobrye-ruki-approval-preview?request_id=REQ-2026-001"
```

Ручное решение координатора:

```bash
bash src/scripts/send-review.sh REQ-2026-001 approve demo-coordinator "Проверено, утверждаю"
```

Возможные значения `decision`: `approve` и `reject`. Повторно обработать уже утверждённый или отклонённый черновик нельзя.

Проверка error workflow:

```bash
bash src/scripts/send-failing-request.sh
cat src/runtime/n8n-errors.jsonl
```

Этот скрипт намеренно отправляет несуществующий ID `REQ-2026-999`: ожидаемая ошибка агента передаётся в workflow 03 и записывается в JSONL-журнал.

### Демонстрационная нагрузка для мониторинга

```bash
bash src/scripts/generate-demo-traffic.sh
```

Скрипт создаёт четыре демонстрационные заявки, обрабатывает их, утверждает первую, отклоняет вторую, две оставляет на ручную проверку и отдельно проверяет обработку неизвестного ID. Для дополнительной нагрузки предусмотрен [demo-traffic.sh](src/scripts/demo-traffic.sh).

## 4. AI toolkit и skills

AI-агент использует пять MCP-инструментов:

| Инструмент | MCP-сервер | Вход | Назначение |
|---|---|---|---|
| `get_event_request` | `crm-mcp` | `request_id: string` | Получить заявку, мероприятие, роли и требования |
| `get_volunteer_candidates` | `crm-mcp` | `event_date: string`, `required_skills: string[]` | Получить доступных кандидатов с навыками и лимитом часов |
| `get_staffing_policy` | `knowledge-mcp` | нет | Прочитать правила центра |
| `save_staffing_draft` | `crm-mcp` | `request_id: string`, `plan: object` | Сохранить черновик для ручного утверждения |
| `review_staffing_draft` | `crm-mcp` | `request_id`, `decision`, `reviewer`, `comment` | Сохранить решение координатора |

Подробное know-how агента описано в [src/agent/skills.md](src/agent/skills.md). В нём зафиксированы три навыка: подготовка черновика, человеческое утверждение и обработка ошибок. Основной код агента — [src/agent/main.py](src/agent/main.py); MCP-серверы — [crm_server.py](src/mcp_servers/crm_server.py) и [knowledge_server.py](src/mcp_servers/knowledge_server.py).

## 5. Мониторинг и алерты

Prometheus собирает встроенные метрики n8n и метрики агента с `/metrics`. Конфигурация сбора — [prometheus.yml](src/monitoring/prometheus.yml), правила — [alerts.yml](src/monitoring/alerts.yml), дашборд — [staffing-automation.json](src/monitoring/grafana/dashboards/staffing-automation.json).

Дашборд «Добрые руки | Центр мониторинга» показывает общее число обработок, успешные и ошибочные обработки, количество операций в процессе, динамику заявок, решения координаторов, длительность подготовки, доступность компонентов, память n8n и задержку Event Loop.

Для алертинга выбраны три метрики:

| Алерт | Условие | Почему важен |
|---|---|---|
| `StaffingWorkflowErrors` | `increase(dobrye_ruki_staffing_errors_total[10m]) >= 2`, `for: 30s` | Повторяющиеся ошибки означают, что координаторы не получают черновики; нужно проверить n8n, MCP и LLM. |
| `StaffingWorkflowSlow` | `dobrye_ruki_staffing_last_duration_seconds > 30`, `for: 1m` | Рост времени обработки задерживает подготовку мероприятий; вероятны проблемы с LLM или MCP. |
| `StaffingWorkflowUnavailable` | `up{job="staffing-agent"} == 0`, `for: 30s` | При недоступности агента основной workflow не сможет подготовить черновик. |

На момент снятия показаний оба target Prometheus (`n8n` и `staffing-agent`) имели статус `UP`. Все три правила алертинга были `INACTIVE`, то есть пороговые условия не выполнялись. Проверенное значение последней успешной обработки — около `20.86` с, что ниже порога `30` с.

## 6. Структура проекта

```text
lab12/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── report.md
└── src/
    ├── agent/
    │   ├── Dockerfile
    │   ├── main.py
    │   ├── requirements.txt
    │   └── skills.md
    ├── data/
    │   ├── event_requests.json
    │   ├── volunteers.json
    │   └── staffing_policy.md
    ├── mcp_servers/
    │   ├── Dockerfile
    │   ├── crm_server.py
    │   └── knowledge_server.py
    ├── n8n-workflows/
    │   ├── 01-staffing-request.json
    │   ├── 02-draft-approval.json
    │   └── 03-error-monitoring.json
    ├── monitoring/
    │   ├── prometheus.yml
    │   ├── alerts.yml
    │   └── grafana/
    │       ├── provisioning/
    │       └── dashboards/staffing-automation.json
    ├── scripts/
    │   ├── check-local.sh
    │   ├── send-demo-request.sh
    │   ├── send-review.sh
    │   ├── send-failing-request.sh
    │   ├── generate-demo-traffic.sh
    │   └── demo-traffic.sh
    └── runtime/                 # локальные черновики и журнал ошибок
```

## 7. Остановка

Остановить контейнеры, сохранив данные в volumes:

```bash
docker compose down
```

Полное удаление volumes также удалит сохранённые данные n8n и Prometheus:

```bash
docker compose down -v
```

Не использовать `down -v`, если требуется сохранить состояние стенда.
