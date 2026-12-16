# Лабораторная работа № 2 — мониторинг CRM «Добрые руки»

## 1. Что мониторится

Выбрана подсистема `api` из архитектуры CRM: она реализует REST API, бизнес-логику и аутентификацию. В исходной архитектуре API находится в private-подсети, слушает порт `8080`, принимает запросы от ALB и обращается к PostgreSQL, Redis, AI, notify и Object Storage. В этой лабораторной работающий экземпляр API заменён учебной заглушкой на FastAPI; внешние зависимости не эмулируются, поскольку цель — показать observability.

Предметные маршруты:
- `GET /api/requests` — заявки организаторов;
- `GET /api/events` — мероприятия;
- `GET /api/assignments` — записи волонтёров.

Три сценария управления нагрузкой доступны на главной странице `/`:
- `GET /api/demo/error` — намеренно возвращает HTTP 500;
- `GET /api/demo/delay` — выполняет медленную операцию 2,5 секунды во вложенном спане `slow-dependency`;
- `POST /api/demo/load` — создаёт 60 параллельно ограниченных запросов к предметным эндпоинтам этого же API.

## 2. Состав стека

Весь стенд запускается через Docker Compose:
- FastAPI — приложение и `/metrics`;
- Prometheus — сбор метрик с интервалом 5 секунд и вычисление правил;
- Grafana — дашборд RED и просмотр логов;
- Loki + Promtail — приём и доставка JSON-логов;
- Jaeger all-in-one — приём OTLP и UI трейсов;
- Alertmanager — маршрутизация алертов на локальный webhook API.

Сервисы находятся в отдельной Docker bridge-сети `monitoring`. Для локальной проверки опубликованы порты: API `8080`, Grafana `3000`, Prometheus `9090`, Alertmanager `9093`, Loki `3100`, Jaeger UI `16686`, OTLP gRPC `4317` и HTTP `4318`.

## 3. Запуск

Требуется установленный Docker Engine и Docker Compose plugin.

```bash
cd lab-2
docker compose config
docker compose up -d --build
docker compose ps
```

Открыть:
- API и кнопки: http://localhost:8080/
- Swagger: http://localhost:8080/docs
- метрики: http://localhost:8080/metrics
- Grafana: http://localhost:3000/ (логин `admin`, пароль `admin`)
- Prometheus: http://localhost:9090/
- Alertmanager: http://localhost:9093/
- Jaeger: http://localhost:16686/

Первичная загрузка образов может занять несколько минут. Для просмотра состояния и логов:
```bash
docker compose ps
docker compose logs -f api prometheus loki promtail
```

## 4. Метрики и RED-дашборд

Приложение экспортирует:
- `crm_http_requests_total{method,path,status}` — число HTTP-запросов;
- `crm_http_errors_total{method,path}` — число ответов 5xx;
- `crm_http_request_duration_seconds_bucket` — гистограмма длительности запроса.

В Grafana автоматически provisioned дашборд **«Добрые руки — API / RED»**:
1. RPS — `sum(rate(crm_http_requests_total[1m]))`;
2. доля 5xx — скорость ошибок / скорость всех запросов;
3. p95 — `histogram_quantile(0.95, ...)` по histogram bucket;
4. RPS по HTTP-статусам;
5. число ошибок по эндпоинтам.

RED означает Rate, Errors, Duration. Гистограмма позволяет рассчитывать перцентили, а не только среднее время ответа.

## 5. Логи

Приложение пишет JSON в stdout и `/var/log/crm/app.log`. Общий Docker volume передаёт файл Promtail, который отправляет записи в Loki. Поля каждой записи включают `timestamp`, `level`, `message`, `service`, `trace_id`; для событий также используется `event`.

В Grafana открыть Explore → источник Loki и выполнить:
```logql
{service="volunteer-crm-api"}
```
Для ошибок:
```logql
{service="volunteer-crm-api", level="error"}
```
Для фильтрации события намеренной ошибки:
```logql
{service="volunteer-crm-api", event="demo_error"}
```
У логов запросов `trace_id` — идентификатор активного спана, если он присутствует в контексте.

## 6. Трейсы

FastAPI автоматически инструментирован `opentelemetry-instrumentation-fastapi`; HTTPX также инструментирован, чтобы дочерние исходящие запросы теста нагрузки попадали в трассировку. SDK экспортирует спаны по OTLP/gRPC в `jaeger:4317`.

В сценарии задержки создаётся вложенный спан `slow-dependency`, в сценарии ошибки — `create-demo-error` со статусом ERROR. В Jaeger выбрать сервис `volunteer-crm-api`, нажать Find Traces и открыть соответствующий трейс. Для ошибки в дереве спанов должен отображаться ошибочный спан. В логе можно скопировать `trace_id` и найти тот же идентификатор в Jaeger через поиск по Trace ID.

## 7. Алерты

В `prometheus/alerts.yml` заданы три правила. Условия специально сделаны достижимыми в учебном стенде:

| Алерт | Условие | Что обнаруживает и чем грозит |
|---|---|---|
| `CRMHighErrorRate` | доля 5xx > 10% за 2 минуты, 10 секунд | API не может обрабатывать часть операций; заявки и записи волонтёров могут быть недоступны |
| `CRMRequestSpike` | более 5 RPS за 1 минуту, 10 секунд | резкий рост нагрузки может исчерпать ресурсы API/БД и увеличить время ответа |
| `CRMHighP95Latency` | p95 > 1 секунды за 2 минуты, 10 секунд | значимая доля запросов обрабатывается медленно; пользователи дольше ждут списки, записи и операции координаторов |

Alertmanager отправляет webhook в `POST /internal/alerts` самого API. Получение уведомления фиксируется JSON-записью приложения с `event="alertmanager_webhook"`, поэтому срабатывание можно увидеть и в Grafana Explore. В Alertmanager также виден статус firing/resolved.

## 8. Проверка сценариев и сбор скриншотов

1. Открыть `http://localhost:8080/` и нажать «Нагрузка». Для устойчивого срабатывания `CRMRequestSpike` повторить несколько раз.
2. Нажать «Создать ошибку» несколько раз. Ошибки увеличивают счётчик 5xx и должны привести к `CRMHighErrorRate`.
3. Нажать «Создать задержку» несколько раз. p95 должен превысить 1 секунду и привести к `CRMHighP95Latency`.
4. Подождать 15–30 секунд (учитываются окна PromQL и `for`), открыть Alertmanager и проверить firing.
5. В Grafana сохранить скриншоты дашборда RED и логов с `demo_error` / `trace_id`.
6. В Jaeger сохранить два скриншота: waterfall задержки с `slow-dependency` и трейс ошибки с красным спаном.
7. Сохранить скриншот Alertmanager со сработавшими правилами.

Если алерт не появился сразу, повторить сценарий: rate и histogram_quantile рассчитываются на скользящем временном окне, поэтому единичный запрос может быть недостаточен. Для сброса стенда:
```bash
docker compose down
```
Удаление всех накопленных данных (включая Grafana/Prometheus/Loki volumes):
```bash
docker compose down -v
```

## 9. Ограничения учебной реализации

Это заглушка одного API-сервиса, а не развёртывание всей VPC. ALB, три AZ, PostgreSQL, Redis, AI и notify не поднимаются. В облачной архитектуре мониторинг должен собирать данные с каждого экземпляра API и инфраструктурных зависимостей; здесь один контейнер используется для воспроизводимой демонстрации метрик, логов, трейсов и алертов. Учебные учётные данные Grafana и открытые порты нельзя переносить в production без изменения конфигурации.
