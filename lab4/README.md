# Лабораторная работа № 4 - Kafka для двух сервисов

Выполнил: Стафеев Иван Алексеевич, K3421

Полный [отчет](report.md) по лабораторной №4.

## 1. Объект исследования

Объект исследования - подсистема асинхронной обработки заявок CRM «Добрые руки». Для передачи событий между сервисами используется Apache Kafka.

Реализованы два сервиса:
- `api-service` - публикация заявок на подбор волонтёров;
- `notify-service` - получение и обработка сообщений из Kafka.

Для обмена используется топик `volunteer-requests`, потребители объединены в группу `volunteer-processors`.

## 2. Компоненты стенда

| Компонент | Роль | Адрес |
|---|---|---|
| `api-service` | Публикация заявок | http://localhost:8001 |
| `notify-service` | Обработка сообщений | http://localhost:8002 и последующие порты |
| Apache Kafka | Брокер сообщений (KRaft) | `kafka:9093` |
| Kafka UI | Управление топиками и просмотр сообщений | http://localhost:8080 |
| Kafka Exporter | Экспорт метрик Kafka | http://localhost:9308 |
| Prometheus | Сбор и хранение метрик | http://localhost:9090 |
| Grafana | Визуализация метрик | http://localhost:3005 |

## 3. Проверка работы Kafka

В ходе работы проверены:
- публикация и обработка заявок через Kafka;
- увеличение числа партиций и распределение нагрузки между потребителями;
- невозможность уменьшения числа партиций существующего топика;
- сохранность сообщений при остановке обработчиков;
- повторное чтение истории посредством сброса offsets;
- удаление сообщений по политике хранения `retention`.

## 4. Мониторинг

Для мониторинга используются Kafka Exporter, Prometheus и Grafana.

В Prometheus собираются метрики доступности брокеров, количества потребителей, текущих offsets и отставания группы (`lag`).

В Grafana создан дашборд для наблюдения за состоянием брокера, партиций и группы потребителей. Также выбраны три метрики для алертинга:
- `kafka_brokers` - доступность брокера;
- `kafka_consumergroup_lag` - отставание потребителей;
- `kafka_consumergroup_members` - количество активных потребителей.

## 5. Структура репозитория

```text
lab4/
├── README.md
├── report.md
├── screenshots
└── src
    ├── docker-compose.yml
    ├── .env
    ├── monitoring
    │   ├── grafana
    │   │   ├── dashboards
    │   │   │   └── kafka.json
    │   │   └── provisioning
    │   │       ├── dashboards
    │   │       │   └── dashboard.yml
    │   │       └── datasources
    │   │           └── prometheus.yml
    │   └── prometheus
    │       └── prometheus.yml
    └── services
        ├── api-service
        │   ├── app.py
        │   ├── Dockerfile
        │   └── requirements.txt
        ├── notify-service
        │   ├── app.py
        │   ├── Dockerfile
        │   └── requirements.txt
        └── topic-init
            ├── Dockerfile
            ├── init_topic.py
            └── requirements.txt
```

## 6. Запуск

Для запуска стенда необходимы Docker Engine и Docker Compose plugin. Из директории `lab4/src` выполнить:

```bash
# Проверка конфигурации
docker compose config

# Сборка и запуск сервисов
docker compose up -d --build

# Проверка состояния контейнеров
docker compose ps
```

Для просмотра логов:

```bash
docker compose logs -f
```

Остановка стенда:

```bash
docker compose down
```