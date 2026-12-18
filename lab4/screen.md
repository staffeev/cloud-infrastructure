## i1.png — «Добрые руки · Сервис заявок» (localhost:8001)

Веб-интерфейс сервиса публикации заявок на волонтёров. Сервис API работает с топиком `volunteer-requests`.

**Форма «Создать заявку на волонтёров»:**
- Мероприятие: **НТО инфохимия предметка**
- Количество волонтёров: **34**
- Организатор: **Анжелика**
- Кнопка: **«Опубликовать событие в Kafka»**

**Таблица «Последние опубликованные заявки»:**

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-E15CE460 | НТО инфохимия предметка | 0 | 2 |
| REQ-4E401DBD | ДОД КТУ январь | 0 | 1 |
| REQ-9C4D99AE | ITMO Family Day 2027 | 0 | 0 |

Внизу ссылка на проверку API: `/healthz`.

---

## i2.png — «Добрые руки · Обработчик уведомлений» (localhost:8002)

Веб-интерфейс consumer-сервиса. Экземпляр **notify-1**, группа **volunteer-processors**, топик **volunteer-requests**.

**Блок «Состояние»:**
- Статус: **running** (зелёный бейдж)
- Успешно обработано этим экземпляром: **3**
- Последняя ошибка: **нет**
- Страница обновляется каждые **4 секунды**

**Таблица «Обработанные заявки»:**

| Request ID | Мероприятие | Partition | Offset | Экземпляр |
|---|---|---|---|---|
| REQ-E15CE460 | НТО инфохимия предметка | 0 | 2 | notify-1 |
| REQ-4E401DBD | ДОД КТУ январь | 0 | 1 | notify-1 |
| REQ-9C4D99AE | ITMO Family Day 2027 | 0 | 0 | notify-1 |

---

## i3.png — UI for Apache Kafka: Overview топика volunteer-requests (localhost:8080)

Kafka UI v0.7.2, кластер **crm**, топик **volunteer-requests**, вкладка **Overview**.

**Параметры топика:**

| Параметр | Значение |
|---|---|
| Partitions | **1** |
| Replication Factor | **1** |
| URP | **0** |
| In Sync Replicas | **1 of 1** |
| Type | **External** |
| Segment Size | **840 Bytes** |
| Segment Count | **1** |
| Clean Up Policy | **DELETE** |
| Message Count | **3** |

**Таблица партиций:**

| Partition ID | Replicas | First Offset | Next Offset | Message Count |
|---|---|---|---|---|
| 0 | 1 | 0 | 3 | 3 |

---

## i4.png — UI for Apache Kafka: Messages топика volunteer-requests

Вкладка **Messages**. Seek Type: **Offset**, Partitions: **All items are selected**, Key Serde: **String**, Value Serde: **String**, сортировка: **Oldest First**.

Статус запроса: **DONE**, время **10 ms**, размер **630 Bytes**, **3 messages consumed**.

**Сообщение offset=0 (развёрнуто):**
- Partition: **0**, Timestamp: **12/18/2026, 01:18:02** (CREATE_TIME)
- Key: **REQ-9C4D99AE** (String, 12 Bytes)
- Value (String, 186 Bytes):
  ```json
  {
    "request_id": "REQ-9C4D99AE",
    "event_name": "ITMO Family Day 2027",
    "volunteers_needed": 145,
    "organizer": "Иван",
    "status": "NEW",
    "created_at": "2026-12-17T22:18:02.831475+00:00"
  }
  ```

**Остальные сообщения (свёрнуты):**

| Offset | Partition | Timestamp | Key |
|---|---|---|---|
| 1 | 0 | 12/18/2026, 01:23:10 | REQ-4E401DBD |
| 2 | 0 | 12/18/2026, 01:23:31 | REQ-E15CE460 |

---

## i5.png — UI for Apache Kafka: Consumer Group volunteer-processors

Вкладка **Consumers**, группа **volunteer-processors**.

**Параметры группы:**

| Параметр | Значение |
|---|---|
| State | **STABLE** (зелёный бейдж) |
| Members | **3** |
| Assigned Topics | **1** |
| Assigned Partitions | **1** |
| Coordinator ID | **1** |
| Total lag | **0** |

**Таблица потребителей:**

| Topic | Consumer Lag |
|---|---|
| volunteer-requests | **0** |


## i6.png — Kafka UI Overview + терминал

**Верхняя часть — UI for Apache Kafka**, кластер **crm**, топик **volunteer-requests**, вкладка **Overview**.

Параметры топика:

| Параметр | Значение |
|---|---|
| Partitions | **3** |
| Replication Factor | **1** |
| URP | **0** |
| In Sync Replicas | **3 of 3** |
| Type | **External** |
| Segment Size | **840 Bytes** |
| Segment Count | **3** |
| Clean Up Policy | **DELETE** |
| Message Count | **3** |

Таблица партиций:

| Partition ID | Replicas | First Offset | Next Offset | Message Count |
|---|---|---|---|---|
| 0 | 1 | 0 | 3 | 3 |
| 1 | 1 | 0 | 0 | 0 |

**Нижняя часть — терминал** (`staffeev@tbook: ~/Documents/cloud-infrastructure/lab4/src`):

Команда `cat .env` выводит:
```
KAFKA_BOOTSTRAP_SERVERS=kafka:9093
KAFKA_TOPIC=volunteer-requests
KAFKA_GROUP_ID=volunteer-processors
TOPIC_PARTITIONS=3
TOPIC_RETENTION_MS=604800000
TOPIC_SEGMENT_MS=15000
PROCESSING_DELAY_MS=3000
```

Команда `docker compose up -d --force-recreate topic-init`:
- Container crm-kafka — **Healthy** (0.7s)
- Container crm-kafka-topic-init-1 — **Started** (1.0s)

Команда `docker compose logs topic-init`:
- `DeprecationWarning: alter_configs has been deprecated. Use incremental_alter_configs instead.`
- **Increased volunteer-requests partitions: 1 -> 3**
- `Applied topic config: retention.ms=604800000, cleanup.policy=delete`

---

## i7.png — Три окна обработчиков уведомлений (notify-1, notify-2, notify-3)

Три вкладки браузера с интерфейсом «Добрые руки · Обработчик уведомлений», группа **volunteer-processors**, топик **volunteer-requests**.

**notify-1** (слева):
- Состояние: **running**
- Успешно обработано: **8**
- Последняя ошибка: нет

Таблица обработанных заявок (8 строк, все Partition 0, Offset от 0 до 7):

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-EF0AF1EA | дод тинт | 0 | 7 |
| REQ-S97E87E8 | Вселенная ИТМО Праздник | 0 | 6 |
| REQ-52CE618A | Забег Белые ночи | 0 | 5 |
| REQ-7FBD934B | РОССТУДСПОРТ: Белые ночи | 0 | 4 |
| REQ-C70C85E4 | НТО БДиМО предметка | 0 | 3 |
| REQ-E15CE460 | НТО инфохимия предметка | 0 | 2 |
| REQ-4E401DBD | ДОД КТУ январь | 0 | 1 |
| REQ-9C4D99AE | ITMO Family Day 2027 | 0 | 0 |

**notify-2** (центр):
- Состояние: **running**
- Успешно обработано: **1**

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-2D512456 | дод общий | 1 | 0 |

**notify-3** (справа):
- Состояние: **running**
- Успешно обработано: **2**

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-69657A59 | дод фтмф | 2 | 1 |
| REQ-F8019C9C | Дод фтми | 2 | 0 |

---

## i8.png — Kafka UI Overview топика volunteer-requests (после добавления сообщений)

Кластер **crm**, топик **volunteer-requests**, вкладка **Overview**.

Параметры топика:

| Параметр | Значение |
|---|---|
| Partitions | **3** |
| Replication Factor | **1** |
| URP | **0** |
| In Sync Replicas | **3 of 3** |
| Type | **External** |
| Segment Size | **3 KB** |
| Segment Count | **3** |
| Clean Up Policy | **DELETE** |
| Message Count | **11** |

Таблица партиций:

| Partition ID | Replicas | First Offset | Next Offset | Message Count |
|---|---|---|---|---|
| 0 | 1 | 0 | 8 | 8 |
| 1 | 1 | 0 | 1 | 1 |
| 2 | 1 | 0 | 2 | 2 |

---

## i9.png — Терминал с изменённым .env и предупреждением Kafka

Терминал `staffeev@tbook: ~/Documents/cloud-infrastructure/lab4/src`.

Команда `cat .env` выводит:
```
KAFKA_BOOTSTRAP_SERVERS=kafka:9093
KAFKA_TOPIC=volunteer-requests
KAFKA_GROUP_ID=volunteer-processors
TOPIC_PARTITIONS=1
TOPIC_RETENTION_MS=604800000
TOPIC_SEGMENT_MS=15000
PROCESSING_DELAY_MS=3000
```
(Значение `TOPIC_PARTITIONS` изменено с 3 на **1**.)

Команда `docker compose up -d --force-recreate topic-init`:
- Container crm-kafka — **Healthy** (0.7s)
- Container crm-kafka-topic-init-1 — **Started** (1.0s)

Команда `docker compose logs topic-init`:
- `DeprecationWarning: alter_configs has been deprecated...`
- **WARNING: requested 1 partitions, but volunteer-requests already has 3. Kafka cannot reduce partition count; keeping 3.**
- `Applied topic config: retention.ms=604800000, cleanup.policy=delete`

---

## i10.png — Два окна обработчиков уведомлений (notify-1 и notify-2)

Две вкладки браузера с интерфейсом «Добрые руки · Обработчик уведомлений».

**notify-1** (слева, localhost:8002):
- Состояние: **running**
- Успешно обработано: **13**
- Последняя ошибка: нет

Таблица обработанных заявок (5 видимых строк):

| Request ID | Мероприятие | Partition | Offset | Экземпляр |
|---|---|---|---|---|
| REQ-235708E4 | меро №5 | 0 | 10 | notify-1 |
| REQ-F6845F17 | меро № | 1 | 2 | notify-1 |
| REQ-58069197 | меро №3 | 1 | 1 | notify-1 |
| REQ-F1437BA5 | меро №2 | 0 | 9 | notify-1 |
| REQ-4A26F479 | меро №1 | 0 | 8 | notify-1 |

**notify-2** (справа):
- Состояние: **running**
- Успешно обработано: **2**
- Последняя ошибка: нет

Таблица обработанных заявок:

| Request ID | Мероприятие | Partition | Offset | Экземпляр |
|---|---|---|---|---|
| REQ-2303D9E9 | меро №4 | 2 | 2 | notify-2 |
| REQ-2D512456 | дод общий | 1 | 0 | notify-2 |


## i11.png — Kafka UI: Consumer Group volunteer-processors (4 members)

Страница `http://localhost:8080/ui/clusters/crm/consumer-groups/volunteer-processors`.

Параметры группы потребителей:

| Параметр | Значение |
|---|---|
| State | **STABLE** (зелёный бейдж) |
| Members | **4** |
| Assigned Topics | **1** |
| Assigned Partitions | **3** |
| Coordinator ID | **1** |
| Total lag | **0** |

Таблица потребителей:

| Topic | Consumer Lag |
|---|---|
| volunteer-requests | **0** |

---

## i12.png — Терминал: остановка контейнеров notify и список запущенных

Терминал `staffeev@tbook: ~/Documents/cloud-infrastructure/lab4/src`.

Команда `docker compose stop notify-1 notify-2 notify-3 notify-4`:
- Container crm-kafka-notify-1-1 — **Stopped** (0.8s)
- Container crm-kafka-notify-3-1 — **Stopped** (0.7s)
- Container crm-kafka-notify-4-1 — **Stopped** (0.6s)
- Container crm-kafka-notify-2-1 — **Stopped** (0.8s)

Команда `docker compose ps` — список запущенных контейнеров:

| NAME | IMAGE | SERVICE | STATUS | PORTS |
|---|---|---|---|---|
| crm-kafka | apache/kafka:4.1.1 | kafka | Up About an hour (healthy) | 0.0.0.0:9092->9092/tcp |
| crm-kafka-api-service-1 | crm-kafka-api-service | api-service | Up About an hour | 0.0.0.0:8001->8000/tcp |
| crm-kafka-grafana-1 | grafana/grafana:11.5.2 | grafana | Up About an hour | 0.0.0.0:3005->3000/tcp |
| crm-kafka-kafka-exporter-1 | danielqsj/kafka-exporter:v1.8.0 | kafka-exporter | Up About an hour | 0.0.0.0:9308->9308/tcp |
| crm-kafka-kafka-ui-1 | provectuslabs/kafka-ui:v0.7.2 | kafka-ui | Up About an hour | 0.0.0.0:8080->8080/tcp |
| crm-kafka-prometheus-1 | prom/prometheus:v3.2.1 | prometheus | Up About an hour | 0.0.0.0:9090->9090/tcp |

Контейнеры notify-1..4 отсутствуют в списке (остановлены).

---

## i13.png — Сервис заявок + Kafka UI Consumer Group (EMPTY)

**Левая часть** — «Добрые руки · Сервис заявок», форма «Создать заявку на волонтёров»:
- Мероприятие: **меро №8 при падении**
- Количество волонтёров: **45**
- Организатор: **орг**
- Кнопка: «Опубликовать событие в Kafka»

Таблица «Последние опубликованные заявки»:

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-11F6D664 | меро №8 при падении | 0 | 16 |
| REQ-87F86374 | меро №7 при падении | 1 | 3 |
| REQ-1F122DC9 | меро №6 при падении | 0 | 15 |
| REQ-34B6E3FD | меро №5 при падении | 2 | 3 |
| REQ-A112060F | меро №4 при падении | 0 | 14 |
| REQ-96CBF063 | меро №3 при падении | 0 | 13 |
| REQ-1BF90028 | меро №2 при падении | 0 | 12 |
| REQ-DF1DADCA | меро №1 при падении | 0 | 11 |

**Правая часть** — Kafka UI, Consumer Group **volunteer-processors**:

| Параметр | Значение |
|---|---|
| State | **EMPTY** (серый бейдж) |
| Members | **0** |
| Assigned Topics | **1** |
| Assigned Partitions | **3** |
| Coordinator ID | **1** |
| Total lag | **8** |

| Topic | Consumer Lag |
|---|---|
| volunteer-requests | **8** |

---

## i14.png — notify-4 обработчик + Kafka UI (STABLE, 1 member) + терминал

**Левая часть** — «Добрые руки · Обработчик уведомлений», экземпляр **notify-4**, группа **volunteer-processors**, топик **volunteer-requests**:
- Состояние: **running**
- Успешно обработано этим экземпляром: **8**
- Последняя ошибка: нет

Таблица «Обработанные заявки»:

| Request ID | Мероприятие | Partition | Offset | Экземпляр |
|---|---|---|---|---|
| REQ-11F6D664 | меро №8 при падении | 0 | 16 | notify-4 |
| REQ-1F122DC9 | меро №6 при падении | 0 | 15 | notify-4 |
| REQ-A112060F | меро №4 при падении | 0 | 14 | notify-4 |
| REQ-34B6E3FD | меро №5 при падении | 2 | 3 | notify-4 |
| REQ-87F86374 | меро №7 при падении | 1 | 3 | notify-4 |
| REQ-96CBF063 | меро №3 при падении | 0 | 13 | notify-4 |
| REQ-1BF90028 | меро №2 при падении | 0 | 12 | notify-4 |
| REQ-DF1DADCA | меро №1 при падении | 0 | 11 | notify-4 |

**Правая верхняя часть** — Kafka UI, Consumer Group **volunteer-processors**:

| Параметр | Значение |
|---|---|
| State | **STABLE** |
| Members | **1** |
| Assigned Topics | **1** |
| Assigned Partitions | **3** |
| Coordinator ID | **1** |
| Total lag | **0** |

| Topic | Consumer Lag |
|---|---|
| volunteer-requests | **0** |

**Правая нижняя часть** — терминал:
Команда `docker compose start notify-4`:
- Container crm-kafka — **Healthy** (0.5s)
- Container crm-kafka-topic-init-1 — **Exited** (0.8s)
- Container crm-kafka-notify-4-1 — **Started** (0.4s)

---

## i15.png — Сервис заявок + Kafka UI Messages (поиск REQ-D82D7341)

**Левая часть** — «Добрые руки · Сервис заявок»:

Форма «Создать заявку на волонтёров»:
- Мероприятие: **Университетская конференция**
- Количество волонтёров: **12**
- Организатор: **Иван**

Таблица «Последние опубликованные заявки»:

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-D82D7341 | ОЧЕНЬ ВАЖНОЕ МЕРОПРИЯТИЕ!!! | 0 | 17 |
| REQ-11F6D664 | меро №8 при падении | 0 | 16 |
| REQ-87F86374 | меро №7 при падении | 1 | 3 |
| REQ-1F122DC9 | меро №6 при падении | 0 | 15 |
| REQ-34B6E3FD | меро №5 при падении | 2 | 3 |

**Правая часть** — Kafka UI, топик **volunteer-requests**, вкладка **Messages**.

Поиск: **REQ-D82D7341**. Результат: **DONE**, 14 ms, 5 KB, **26 messages consumed**.

Найдено сообщение (offset=17, partition=0, timestamp=12/18/2026, 02:41:40):
- Key: **REQ-D82D7341** (String, 12 Bytes)
- Value (String, 229 Bytes):
  ```json
  {
    "request_id": "REQ-D82D7341",
    "event_name": "ОЧЕНЬ ВАЖНОЕ МЕРОПРИЯТИЕ!!!",
    "volunteers_needed": 45,
    "organizer": "Важная шишка",
    "status": "NEW",
    "created_at": "2026-12-17T23:41:40.674531+00:00"
  }
  ```

## i16.png — Сервис заявок + Kafka UI Consumer Group (STABLE, 4 members)

**Левая часть** — «Добрые руки · Сервис заявок» (localhost):

Форма «Создать заявку на волонтёров»:
- Мероприятие: **Университетская конференция**
- Количество волонтёров: **12**
- Организатор: **Иван**

Таблица «Последние опубликованные заявки»:

| Request ID | Мероприятие | Partition | Offset |
|---|---|---|---|
| REQ-D82D7341 | ОЧЕНЬ ВАЖНОЕ МЕРОПРИЯТИЕ!!! | 0 | 17 |
| REQ-11F6D664 | меро №8 при падении | 0 | 16 |
| REQ-87F86374 | меро №7 при падении | 1 | 3 |
| REQ-1F122DC9 | меро №6 при падении | 0 | 15 |
| REQ-34B6E3FD | меро №5 при падении | 2 | 3 |

**Правая часть** — Kafka UI, Consumer Group **volunteer-processors**:

| Параметр | Значение |
|---|---|
| State | **STABLE** |
| Members | **4** |
| Assigned Topics | **1** |
| Assigned Partitions | **3** |
| Coordinator ID | **1** |
| Total lag | **0** |

| Topic | Consumer Lag |
|---|---|
| volunteer-requests | **0** |

---

## i17.png — Kafka UI: Reset Offsets для volunteer-processors

Страница `http://localhost:8080/ui/clusters/crm/consumer-groups/volunteer-processors/reset`.

Форма сброса оффсетов:

| Поле | Значение |
|---|---|
| Topic | **volunteer-requests** |
| Reset Type | **EARLIEST** |
| Partitions | **All items are selected** |

Кнопка: **Reset Offsets**

---

## i18.png — Kafka UI: список Consumer Groups

Страница `http://localhost:8080/ui/clusters/crm/consumer-groups/`.

Таблица групп потребителей:

| Group ID | Num Of Members | Num Of Topics | Consumer Lag | Coordinator | State |
|---|---|---|---|---|---|
| volunteer-processors | **0** | **1** | **26** | **1** | **EMPTY** |

---

## i19.png — Обработчик уведомлений notify-3 (localhost:8004), до сброса

«Добрые руки · Обработчик уведомлений», экземпляр **notify-3**, группа **volunteer-processors**, топик **volunteer-requests**.

**Состояние:**
- Статус: **running**
- Успешно обработано этим экземпляром: **2**
- Последняя ошибка: нет
- Страница обновляется каждые 4 секунды

**Таблица «Обработанные заявки»:**

| Request ID | Мероприятие | Partition | Offset | Экземпляр |
|---|---|---|---|---|
| REQ-2D512456 | дод общий | 1 | 0 | notify-3 |
| REQ-9C4D99AE | ITMO Family Day 2027 | 0 | 0 | notify-3 |

---

## i20.png — Обработчик уведомлений notify-3 (localhost:8004), после сброса оффсетов

«Добрые руки · Обработчик уведомлений», экземпляр **notify-3**, группа **volunteer-processors**, топик **volunteer-requests**.

**Состояние:**
- Статус: **running**
- Успешно обработано этим экземпляром: **26**
- Последняя ошибка: нет
- Страница обновляется каждые 4 секунды

**Таблица «Обработанные заявки»:**

| Request ID | Мероприятие | Partition | Offset | Экземпляр |
|---|---|---|---|---|
| REQ-D82D7341 | ОЧЕНЬ ВАЖНОЕ МЕРОПРИЯТИЕ!!! | 0 | 17 | notify-3 |
| REQ-11F6D664 | меро №8 при падении | 0 | 16 | notify-3 |
| REQ-1F122DC9 | меро №6 при падении | 0 | 15 | notify-3 |
| REQ-A112060F | меро №4 при падении | 0 | 14 | notify-3 |

## i21.png — Терминал: изменение retention policy

Терминал `staffeev@tbook: ~/Documents/cloud-infrastructure/lab4/src`.

Команда `cat .env`:
```
KAFKA_BOOTSTRAP_SERVERS=kafka:9093
KAFKA_TOPIC=volunteer-requests
KAFKA_GROUP_ID=volunteer-processors

TOPIC_PARTITIONS=3
TOPIC_RETENTION_MS=60000
TOPIC_SEGMENT_MS=15000

PROCESSING_DELAY_MS=3000
```
(`TOPIC_RETENTION_MS` изменён с 604800000 на **60000** — 60 секунд.)

Команда `docker compose up -d --force-recreate topic-init`:
- Container crm-kafka — **Healthy** (0.7s)
- Container crm-kafka-topic-init-1 — **Started** (1.0s)

Команда `docker compose logs topic-init`:
- `DeprecationWarning: alter_configs has been deprecated...`
- `Topic volunteer-requests already has 3 partitions.`
- **Applied topic config: retention.ms=60000, cleanup.policy=delete**

---

## i22.png — Kafka UI Messages: 7 сообщений в топике

Топик **volunteer-requests**, вкладка **Messages**. Seek Type: Offset, Partitions: All items are selected, Key/Value Serde: String, сортировка: Oldest First.

Статус: **DONE**, 5 ms, 1 KB, **7 messages consumed**.

**Сообщение offset=4 (развёрнуто):**
- Partition: **1**, Timestamp: **12/18/2026, 02:53:06** (CREATE_TIME)
- Key: **REQ-BA9F8D4A** (String, 12 Bytes)
- Value (String, 199 Bytes):
  ```json
  {
    "request_id": "REQ-BA9F8D4A",
    "event_name": "тайминг №1",
    "volunteers_needed": 45,
    "organizer": "Важная шишка",
    "status": "NEW",
    "created_at": "2026-12-17T23:53:06.176917+00:00"
  }
  ```

**Остальные сообщения (свёрнуты):**

| Offset | Partition | Timestamp | Key |
|---|---|---|---|
| 5 | 1 | 12/18/2026, 02:53:09 | REQ-8755C3DE |
| 18 | 0 | 12/18/2026, 02:53:13 | REQ-22542916 |
| 4 | 2 | 12/18/2026, 02:53:50 | REQ-DF39C5DF |
| 19 | 0 | 12/18/2026, 02:53:54 | REQ-87C89DAC |
| 20 | 0 | 12/18/2026, 02:53:57 | REQ-F33A845D |
| 21 | 0 | 12/18/2026, 02:54:00 | REQ-3AC42A46 |

---

## i23.png — Kafka UI Messages: No messages found

Топик **volunteer-requests**, вкладка **Messages**. Те же параметры поиска (Offset, All partitions, String/String, Oldest First).

Статус: **DONE**, 0 ms, 0 Bytes, **0 messages consumed**.

Сообщение: **No messages found**.

Кнопки Back/Next неактивны.

---

## i24.png — Prometheus Targets: kafka-exporter

Страница `http://localhost:9090/targets`, раздел **Status → Target health**.

**Job: kafka-exporter** — **1 / 1 up** (зелёный индикатор).

| Endpoint | Labels | Last scrape | State |
|---|---|---|---|
| http://kafka-exporter:9308/metrics | instance="kafka-exporter:9308", job="kafka-exporter" | 4.071s ago, 34ms | **UP** (зелёный) |

---

## i25.png — Prometheus Query: kafka_topic_partition_current_offset

Страница `http://localhost:9090/query`.

**Верхняя часть** — два запроса в строке (свёрнуты):
- `kafka_consumergroup_lag{consumergroup="volunteer-processors", instance="kafka-exporter:9308", job="kafka-exporter", partition="1", topic="volunteer-requests"}` → **0**
- `kafka_consumergroup_lag{consumergroup="volunteer-processors", instance="kafka-exporter:9308", job="kafka-exporter", partition="2", topic="volunteer-requests"}` → **0**

**Запрос 1:** `kafka_brokers`
- Результат (Table): `kafka_brokers{instance="kafka-exporter:9308", job="kafka-exporter"}` → **1**

**Запрос 2:** `kafka_topic_partition_current_offset`
- View: **Graph**, диапазон: **1h**, разрешение: Medium res.
- Load time: 32ms, Result series: 1 (но на графике видно несколько линий).

**График** (ось Y: 0–80, ось X: 11:00pm–11:55pm, 12/17/26):

Видны несколько линий (по легенде внизу):
- 🟢 Зелёная (`partition="0", topic="__consumer_offsets"`) — растёт ступенчато от ~24 до ~74, резкий скачок в районе 11:48pm–11:50pm.
- 🔵 Голубая (`partition="0", topic="volunteer-requests"`) — растёт от ~10 до ~22, скачок в районе 11:53pm.
- 🟠 Оранжевая (`partition="1", topic="__consumer_offsets"`) — низкая, ~3–5.
- 🟣 Фиолетовая (`partition="1", topic="volunteer-requests"`) — низкая, ~5.

Легенда (частично видна):
- `kafka_topic_partition_current_offset{instance="kafka-exporter:9308", job="kafka-exporter", partition="0", topic="__consumer_offsets"}`
- `kafka_topic_partition_current_offset{instance="kafka-exporter:9308", job="kafka-exporter", partition="0", topic="volunteer-requests"}`
- `kafka_topic_partition_current_offset{instance="kafka-exporter:9308", job="kafka-exporter", partition="1", topic="__consumer_offsets"}`
- `kafka_topic_partition_current_offset{instance="kafka-exporter:9308", job="kafka-exporter", partition="1", topic="volunteer-requests"}`

## i26.png — Grafana Dashboard: «Добрые руки — Kafka overview 2»

Страница `http://localhost:3005/d/dobrye-ruki-kafka/dobrye-ruki-e28094-kafka-overview-2`.

**Фильтры сверху:**
- Топик: **volunteer-requests**
- Группа потребителей: **volunteer-processors**
- Диапазон: **Last 30 minutes**, Refresh: **10s**

---

**Верхний ряд — статические панели (стат-карточки):**

| Панель | Значение |
|---|---|
| **Kafka-брокеры** | **1** |
| **Партиции топика** | **3** |
| **Участники группы** | **4** (график показывает рост с 0 до 4) |
| **Общий lag** | **0** (график показывает пик и спад до 0) |

---

**Средний ряд — графики:**

**«Отставание по партициям» (Consumer lag by partition):**
- Ось Y: 0–20
- Ось X: 02:50 – 03:15
- 🟢 **partition 0** (зелёная) — пик ~**18** в районе 02:48, затем спад до 0 к 02:50. Небольшие всплески ~1 в 02:53, 03:08, 03:13.
- 🟡 **partition 1** (жёлтая) — небольшие всплески ~1 в 02:53, 03:08, 03:13.
- 🔵 **partition 2** (голубая) — небольшие всплески ~1 в 02:53, 03:08, 03:13.

**«Текущие offsets» (Current offsets):**
- Ось Y: 0–25
- Ось X: 02:50 – 03:15
- 🟢 **partition 0** (зелёная) — ступенчатый рост: ~18 → ~22 (в 02:53) → ~23 (в 03:08) → ~24 (в 03:13).
- 🟡 **partition 1** (жёлтая) — рост: ~4 → ~6 (в 02:53) → ~10 (в 03:08) → ~12 (в 03:13).
- 🔵 **partition 2** (голубая) — рост: ~4 → ~5 (в 02:53) → ~8 (в 03:08) → ~9 (в 03:13).

---

**Нижний ряд:**

**«Реплики: назначено и синхронизировано»:**
- Ось Y: 0–2
- Ось X: 02:50 – 03:15
- Все три линии (**Назначено · p0** зелёная, **Назначено · p1** жёлтая, **Назначено · p2** голубая) стабильно на уровне **1**.
- Линии **B ISR · p0/p1/p2** (оранжевая, красная, голубая) не видны (значение 0 или отсутствуют).

**«Lag по партициям — текущее состояние» (таблица):**

| Time | kafka_consumergroup_lag | __name__ | consumergroup | instance |
|---|---|---|---|---|
| 2026-12-18 02:46:15 | **0** | kafka_consumergrou... | volunteer-processors | kafka-exporter:93... |
| 2026-12-18 02:46:30 | **0** | kafka_consumergrou... | volunteer-processors | kafka-exporter:93... |
| 2026-12-18 02:46:45 | **0** | kafka_consumergrou... | volunteer-processors | kafka-exporter:93... |
| 2026-12-18 02:47:00 | **0** | kafka_consumergrou... | volunteer-processors | kafka-exporter:93... |
| 2026-12-18 02:47:15 | **18** | kafka_consumergrou... | volunteer-processors | kafka-exporter:93... |

Внизу селектор метрик: `kafka_consumergroup_lag, __name__, consumergroup, instance, job, partition, topic`.

