# Лабораторная работа № 6 — Репликация базы данных PostgreSQL

Выполнил: Стафеев Иван Алексеевич, K3421

Полный [отчет](report.md) по лабораторной работе № 6.

## 1. Объект исследования

Объект исследования — база данных CRM-системы университета ИТМО «Добрые руки», предназначенной для управления волонтёрской деятельностью.

В качестве СУБД выбрана **PostgreSQL 16**. Она подходит для хранения связанных сущностей CRM: волонтёров, мероприятий и записей на мероприятия. Реляционная модель и транзакции позволяют поддерживать целостность данных при одновременной работе пользователей.

Для повышения доступности чтения настроена асинхронная потоковая репликация PostgreSQL: один узел primary и один standby.

## 2. Компоненты стенда

Стенд развернут с помощью Docker Compose.

| Компонент | Роль | Адрес |
|---|---|---|
| `app` | FastAPI-приложение CRM | [http://localhost:8080](http://localhost:8080) |
| Swagger UI | Документация API | [http://localhost:8080/docs](http://localhost:8080/docs) |
| `postgres-primary` | Основная БД, обработка записей | `localhost:5433` |
| `postgres-replica` | Standby, обработка чтений | `localhost:5434` |
| `metrics-exporter` | Экспорт метрик PostgreSQL | [http://localhost:9187/metrics](http://localhost:9187/metrics) |
| Prometheus | Сбор и хранение метрик | [http://localhost:9090](http://localhost:9090) |
| Grafana | Дашборд мониторинга | [http://localhost:3002](http://localhost:3002) |

Основные параметры подключения и внешние порты вынесены в `.env`.

## 3. Репликация и работа приложения

В PostgreSQL настроена асинхронная streaming replication. Primary записывает изменения в WAL, а standby получает и применяет их.

В приложении реализовано разделение операций:

- создание записей и массовая загрузка выполняются через primary;
- получение списка записей выполняется через standby;
- адреса узлов задаются переменными окружения.

Для демонстрации replication lag предусмотрена возможность приостановить применение WAL на реплике и затем возобновить его.

## 4. Проверка отказоустойчивости

В ходе лабораторной работы проверены:

- работа primary и standby;
- передача изменений посредством streaming replication;
- отставание реплики при приостановке WAL replay;
- восстановление актуальности реплики после возобновления replay;
- недоступность записи после остановки primary;
- ручное повышение standby до primary с помощью `pg_ctl promote`;
- переключение приложения на новый primary.

После failover бывшая реплика становится основным узлом. Для восстановления полноценной схемы с отдельным standby старый primary необходимо повторно синхронизировать с новым.

## 5. Мониторинг

Для мониторинга используются отдельный exporter PostgreSQL, Prometheus и Grafana.

На дашборде отображаются:

- доступность primary и replica;
- состояние WAL replay;
- отставание реплики в байтах WAL;
- количество активных подключений;
- размер базы данных.

Для алертинга выбраны три показателя:

- `pg_replica_up` — обнаружение недоступности реплики;
- `pg_replication_lag_bytes` — обнаружение значительного отставания по WAL;
- `pg_replica_replay_paused` — обнаружение приостановки применения WAL.

Настроены правила Prometheus `PostgreSQLReplicaDown`, `PostgreSQLReplicationLagHigh` и `PostgreSQLReplayPaused`.

## 6. Структура проекта

```text
lab6/
├── .env
├── .env.example
├── docker-compose.yml
└── src/
    ├── Dockerfile
    ├── app.py
    ├── metrics_exporter.py
    ├── requirements.txt
    ├── templates/
    │   └── index.html
    ├── postgres/
    │   ├── Dockerfile
    │   ├── primary-init.sh
    │   └── standby-entrypoint.sh
    ├── prometheus/
    │   ├── prometheus.yml
    │   └── rules/
    │       └── replication-alerts.yml
    └── grafana/
        ├── dashboards/
        │   └── postgres-replication.json
        └── provisioning/
            ├── dashboards/
            └── datasources/
```

## 7. Запуск

Для запуска стенда необходимы Docker Engine и Docker Compose plugin.

Из директории `lab6` выполнить:

```bash
# Проверка конфигурации
docker compose config

# Сборка и запуск
docker compose up -d --build

# Проверка состояния контейнеров
docker compose ps
```

Для просмотра логов:

```bash
docker compose logs -f
```

Остановка стенда без удаления данных:

```bash
docker compose down
```

Для изменения внешних портов необходимо отредактировать соответствующие переменные в `.env`.

## 8. Результат

В ходе лабораторной работы развернут кластер PostgreSQL с асинхронной потоковой репликацией, реализовано разделение операций чтения и записи, продемонстрировано отставание standby и выполнен ручной failover.

Дополнительно настроен мониторинг состояния базы данных и репликации с помощью Prometheus и Grafana.