# Лаба 12 — автоматизация DevOps-процесса с n8n + AI
## Кейс: CRM «Добрые руки» — подготовка и утверждение волонтёрской расстановки

## 1. Кейс

CRM «Добрые руки» помогает организаторам мероприятий и волонтёрскому центру. С заявками работают организаторы, координаторы площадок и сотрудники волонтёрского центра; волонтёры указывают навыки, доступность и ограничения по длительности смены. Перед мероприятием координатор вручную читает заявку, разбивает её на роли, ищет подходящих людей, проверяет доступность и часы, а затем согласует расстановку. На это уходит время, а нехватка людей и пересечения смен могут обнаружиться слишком поздно.

Автоматизация помогает координаторам волонтёрского центра. После поступления заявки n8n проверяет её формат и запускает AI Agent. Агент получает данные CRM и правила через два MCP-сервера, предлагает расстановку и проходит детерминированную проверку в Python. Черновик сохраняется в CRM. Если есть дефицит волонтёров, workflow отдельно помечает результат для внимания координатора. Затем координатор просматривает черновик и утверждает или отклоняет его отдельным workflow. AI не принимает кадровых решений и не отправляет сообщения волонтёрам.

**Триггер →** webhook с ID заявки → проверка входных данных → получение данных и правил через MCP → AI-черновик → программная валидация → сохранение черновика → уведомление о дефиците / готовности → просмотр и решение координатора → запись решения в CRM.

## 2. Архитектура

- **n8n** — оркестратор трёх workflow: приём заявки, человеческое утверждение, журналирование ошибок.
- **FastAPI AI Agent** — обращается к FreeLLMAPI по OpenAI-compatible API, управляет MCP-вызовами, валидирует ответ модели.
- **crm-mcp** — мок CRM: заявки, доступность волонтёров, черновики и решения координатора.
- **knowledge-mcp** — read-only MCP-сервер с правилами распределения.
- **Prometheus** — собирает метрики агента и n8n, вычисляет alert rules.
- **Grafana** — дашборд с тремя графиками.
- **FreeLLMAPI** — внешний по отношению к Docker Compose локальный OpenAI-compatible API на хосте, порт по умолчанию 3001.

### Три workflow

| Workflow | Триггер | Что делает | Результат |
|---|---|---|---|
| `01 — заявка и черновик` | POST webhook `/dobrye-ruki/staffing-request` | Проверяет ID, вызывает агента с retry, считает дефицит и ветвится по результату | JSON-ответ со статусом и сохранённым черновиком |
| `02 — утверждение черновика` | GET preview и POST review webhooks | Показывает черновик; проверяет решение координатора и сохраняет его через MCP | Статус `approved` или `rejected` |
| `03 — журнал ошибок` | n8n Error Trigger | Нормализует сведения об ошибке и отправляет их агенту | Запись в `src/runtime/n8n-errors.jsonl` |

### MCP-серверы и AI toolkit

Агенту доступны **5 инструментов** (верхняя граница требования 3–5):

| Инструмент | MCP-сервер | Вход | Назначение |
|---|---|---|---|
| `get_event_request` | `crm-mcp` | `request_id: string` | Получить заявку мероприятия |
| `get_volunteer_candidates` | `crm-mcp` | `event_date: string`, `required_skills: string[]` | Получить доступных кандидатов с навыками и лимитом часов |
| `get_staffing_policy` | `knowledge-mcp` | нет | Получить правила центра |
| `save_staffing_draft` | `crm-mcp` | `request_id: string`, `plan: object` | Сохранить черновик для человеческой проверки |
| `review_staffing_draft` | `crm-mcp` | `request_id`, `decision`, `reviewer`, `comment` | Записать решение координатора |

Skills агента подробно описаны в `src/agent/skills.md`: последовательность работы, ограничения модели, программная проверка и правила человеческого утверждения.

## 3. Структура проекта

Все рабочие файлы, исходники, конфиги, workflow и скрипты расположены в `src/`. `docker-compose.yml` находится на одном уровне с `src/`.

```text
lab12/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── report.md
└── src/
    ├── n8n-workflows/
    │   ├── 01-staffing-request.json
    │   ├── 02-draft-approval.json
    │   └── 03-error-monitoring.json
    ├── agent/
    │   ├── main.py
    │   ├── Dockerfile
    │   └── skills.md
    ├── mcp_servers/
    │   ├── crm_server.py
    │   ├── knowledge_server.py
    │   └── Dockerfile
    ├── data/
    ├── scripts/
    ├── monitoring/
    └── runtime/
```

## 4. Требования и важные замечания

- Docker Engine и Docker Compose plugin.
- FreeLLMAPI запущен на компьютере-хосте и доступен из Docker.
- В FreeLLMAPI есть API key и доступна модель через `model: auto`.
- Интернет для загрузки Docker-образов и Python-пакетов при первой сборке.

**В n8n не нужно подключать модель в разделе “Connect a model”.** n8n не вызывает LLM напрямую. AI работает в нашем FastAPI Agent, который обращается к FreeLLMAPI. Поэтому при первом создании владельца n8n этот шаг можно пропустить.

## 5. Настройка и первый запуск

Открой терминал в каталоге `lab12`:

```bash
cd ~/Documents/cloud-infrastructure/lab12
```

### Шаг 1. Создать `.env`

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

Заполни:

```env
N8N_PORT=5678
PROMETHEUS_PORT=9092
GRAFANA_PORT=3012

FREELLMAPI_HOST=host.docker.internal
FREELLMAPI_PORT=3001

LLM_BASE_URL=
LLM_API_KEY=ВСТАВЬ_API_KEY_ОТ_FREELLMAPI
LLM_MODEL=auto
LLM_TIMEOUT_SECONDS=90
DEMO_REQUEST_ID=REQ-2026-001
```

`LLM_BASE_URL` оставь пустым: Compose сформирует `http://host.docker.internal:3001/v1`. Не указывай `localhost`: внутри контейнера это сам контейнер, а не Ubuntu-хост. На Linux Compose добавляет `host.docker.internal:host-gateway`. Если FreeLLMAPI слушает только `127.0.0.1`, контейнер может не достучаться до него: сервис должен принимать подключения через интерфейс, доступный Docker, с учётом firewall.

Не помещай API key в workflow JSON, Python, Dockerfile или README. `.env` исключён из Git. Нужен ключ FreeLLMAPI, а не ключ Claude Code.

### Шаг 2. Пересобрать и запустить

```bash
docker compose build --no-cache agent crm-mcp knowledge-mcp
docker compose up -d
docker compose ps
```

Дождись `healthy` у `agent` и `n8n`. Проверить логи:

```bash
docker compose logs --tail=80 agent crm-mcp knowledge-mcp n8n
```

Зависимости Python закреплены в `src/requirements.txt`, включая `pydantic==2.13.5` для совместимости с используемой версией MCP. Если до этого запускалась предыдущая версия проекта, пересборка нужна; удалять volumes не нужно.

Проверка API агента:

```bash
curl -sS http://localhost:8095/health
```

Порт агента не публикуется на хост по умолчанию, поэтому эта команда с хоста может не сработать. Используй проверку из контейнера:

```bash
docker compose exec agent python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8095/health').read().decode())"
```

### Шаг 3. Создать владельца n8n

Открой `http://localhost:5678` (или свой `N8N_PORT`). Создай локального owner-пользователя. На экране **Connect a model** пропусти подключение модели: оно не требуется для этой реализации.

### Шаг 4. Импортировать workflow

В n8n импортируй по очереди три файла через меню Workflows → Import from File:

1. `src/n8n-workflows/01-staffing-request.json`
2. `src/n8n-workflows/02-draft-approval.json`
3. `src/n8n-workflows/03-error-monitoring.json`

После импорта открой каждый workflow и сохрани его. Активируй все три workflow переключателем **Active**. В workflow `03 — журнал ошибок` после активации открой Settings и запомни его в списке доступных error workflows.

### Шаг 5. Привязать Error Workflow

Для workflow `01` и `02`:

1. Открой workflow.
2. Перейди в Settings.
3. В поле **Error workflow** выбери `03 — Добрые руки: журнал ошибок`.
4. Сохрани настройки.

Теперь необработанная ошибка основного workflow запускает Error Trigger workflow. HTTP-запрос к AI Agent в workflow `01` также настроен на три попытки с интервалом 3 секунды.

## 6. Демонстрация сквозного сценария

### Сценарий A — заявка → AI → MCP → черновик

Убедись, что FreeLLMAPI запущен, затем выполни:

```bash
bash src/scripts/send-demo-request.sh
```

Или вручную:

```bash
curl -X POST http://localhost:5678/webhook/dobrye-ruki/staffing-request \
  -H 'Content-Type: application/json' \
  -d '{"request_id":"REQ-2026-001"}'
```

Ожидаемый результат:
- `status` равен `draft_pending_human_approval`;
- в `plan.positions` перечислены роли и ID волонтёров;
- для каждой роли рассчитан `shortage`;
- `human_approval_required` равен `true`;
- `storage.saved` равен `true`;
- в сообщении n8n будет указано, есть ли дефицит.

Проверь файл, который создал CRM MCP:

```bash
cat src/runtime/REQ-2026-001-staffing-draft.json
```

Открой Executions в n8n и выбери успешное выполнение. Посмотри данные в узлах проверки, HTTP Agent, сводки и ветвления.

### Сценарий B — просмотр и решение координатора

До утверждения черновик можно просмотреть:

```bash
curl "http://localhost:5678/webhook/dobrye-ruki/draft-preview?request_id=REQ-2026-001"
```

Утвердить:

```bash
bash src/scripts/send-review.sh REQ-2026-001 approve demo-coordinator "Проверено, утверждаю"
```

Либо отклонить (для отдельной демонстрации сначала повторно запусти сценарий A, чтобы создать новый черновик со статусом ожидания):

```bash
bash src/scripts/send-review.sh REQ-2026-001 reject demo-coordinator "Нужно перераспределить роли"
```

Проверь, что в `src/runtime/REQ-2026-001-staffing-draft.json` поле `status` стало `approved` или `rejected`, а объект `review` содержит координатора, комментарий и время. Решение проходит через `review_staffing_draft` на CRM MCP.

### Сценарий C — ошибка и журналирование

Отправь корректно сформированный, но несуществующий ID:

```bash
bash src/scripts/send-failing-request.sh
```

Агент не найдёт заявку через CRM MCP, workflow завершится ошибкой, а настроенный Error Workflow должен записать событие. Проверь:

```bash
tail -n 5 src/runtime/n8n-errors.jsonl
```

В n8n → Executions найди неуспешный запуск `01` и отдельный запуск `03`.

**Важно:** ошибку не нужно вызывать до успешной демонстрации основного сценария. Ошибка — отдельный тест обработки отказа.

## 7. Мониторинг

Открой:

- Prometheus: `http://localhost:9092/targets`
- Prometheus Alerts: `http://localhost:9092/alerts`
- Grafana: `http://localhost:3012`

В Grafana автоматически загружается dashboard **«Добрые руки · Автоматизация расстановки»**. В нём три графика:

1. **Успешно обработанные заявки** — `dobrye_ruki_staffing_requests_total{result="success"}`. Показывает, сколько заявок завершилось сохранением черновика.
2. **Ошибки подготовки** — `dobrye_ruki_staffing_errors_total`. Показывает сбои AI Agent, MCP, валидации и сохранения.
3. **Длительность последней обработки** — `dobrye_ruki_staffing_last_duration_seconds`. Показывает, сколько времени занял последний успешный цикл.

Prometheus также собирает доступность (`up`) и метрики n8n. После тестовых запросов обнови dashboard и выбери диапазон `Last 15 minutes` или `Last 30 minutes`.

### Три метрики, по которым настроены алерты

| Alert rule | Условие | Почему важно |
|---|---|---|
| `StaffingWorkflowErrors` | `increase(dobrye_ruki_staffing_errors_total[10m]) >= 2` | Две и более ошибки за 10 минут означают, что координаторы могут остаться без черновиков. Нужно проверить AI API, MCP и входные данные. |
| `StaffingWorkflowSlow` | `dobrye_ruki_staffing_last_duration_seconds > 30` | Долгая обработка задерживает подготовку мероприятия; вероятные причины — медленный LLM API или зависимость. |
| `StaffingWorkflowUnavailable` | `up{job="staffing-agent"} == 0` | Если агент недоступен, n8n не сможет завершить основной сценарий. Это критическая неисправность. |

Правила находятся в `src/monitoring/alerts.yml`. После демонстрации можно открыть Prometheus → Alerts и показать все три правила. Алерт по длительности сработает только если последняя успешная обработка превысит 30 секунд; это порог мониторинга, а не обязательный результат теста.

## 8. Что именно сдавать и какие скриншоты сделать

### Файлы

В папке кейса должны остаться:

- `README.md` — кейс, запуск и обоснование трёх метрик для алертов;
- `src/n8n-workflows/01-staffing-request.json`;
- `src/n8n-workflows/02-draft-approval.json`;
- `src/n8n-workflows/03-error-monitoring.json`;
- `src/agent/skills.md`;
- `src/agent/` и `src/mcp_servers/` — код агента и MCP-серверов;
- `src/monitoring/` — конфигурация Prometheus, alert rules и Grafana dashboard;
- `src/data/` — синтетические данные для воспроизводимого демо.

### Скриншоты

Сохрани скриншоты в `screenshots/` (папка уже создана):

| Файл | Что должно быть видно | Что доказывает |
|---|---|---|
| `01-containers.png` | `docker compose ps`, все 6 сервисов запущены, agent/n8n healthy | Локальный запуск системы |
| `02-workflow-staffing.png` | Полный canvas workflow 01 с узлами и ветвлением | Триггер, обычные шаги, AI Agent call, retry и ветвление |
| `03-workflow-execution.png` | Успешное выполнение workflow 01 и JSON-ответ | Сквозная работа от webhook до черновика |
| `04-workflow-approval.png` | Canvas workflow 02 и успешный execution | Human-in-the-loop |
| `05-draft-approved.png` | Терминал с JSON черновика, где `status: approved` и есть `review` | Решение сохранено через CRM MCP |
| `06-error-workflow.png` | Error Trigger workflow и его execution | Обработка ошибок |
| `07-error-journal.png` | Терминал с `tail src/runtime/n8n-errors.jsonl` | Ошибка записана в журнал |
| `08-grafana-dashboard.png` | Общий dashboard со всеми тремя панелями | Мониторинг системы |
| `09-grafana-success.png` | Крупный скриншот панели успешных заявок | Первый график мониторинга |
| `10-grafana-errors.png` | Крупный скриншот панели ошибок | Второй график мониторинга |
| `11-grafana-duration.png` | Крупный скриншот панели длительности | Третий график мониторинга |
| `12-prometheus-alerts.png` | Prometheus → Alerts со списком трёх правил | Настроенные alert rules |

Для трёх обязательных графиков достаточно `09`, `10`, `11`; общий `08` полезен как обзор. Не подменяй скриншоты реального выполнения картинками из README.

## 9. Полезные команды

```bash
# Статус сервисов
docker compose ps

# Логи AI Agent и MCP
docker compose logs -f agent crm-mcp knowledge-mcp

# Логи n8n
docker compose logs -f n8n

# Последний черновик
cat src/runtime/REQ-2026-001-staffing-draft.json

# Журнал ошибок
tail -n 20 src/runtime/n8n-errors.jsonl

# Остановить контейнеры, сохранив данные
docker compose down

# Запустить снова
docker compose up -d
```

Не выполняй `docker compose down -v`, если хочешь сохранить n8n workflows/учётную запись и данные Prometheus. Для обычного перезапуска достаточно `down` и `up -d`.

## 10. GitLab и Keycloak из предыдущих лабораторных

Лаба 12 не изменяет существующие GitLab и Keycloak и не подключается к их Docker-сети. В этой автоматизации прикладные системы — мок CRM и база правил, доступные через MCP. Так мы не затрагиваем рабочую конфигурацию SSO из предыдущих лабораторных.

## 11. Ограничения демонстрации

Данные мероприятия и волонтёров синтетические. `crm-mcp` имитирует API CRM локальными JSON-файлами, а не подключается к production-базе. Черновики и журнал ошибок сохраняются в `src/runtime/`. В реальной системе потребовались бы аутентификация координатора, разграничение прав, аудит, защита персональных данных и транзакционное API CRM.
