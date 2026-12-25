# Лабораторная работа № 10 — GitLab команды «Добрые руки»

Выполнил: Стафеев Иван Алексеевич, K3421

Полный [отчет](report.md) по лабораторной работе № 10.

## 1. Объект и назначение стенда

Объект исследования — CRM-система ИТМО «Добрые руки» для управления волонтерской деятельностью. Внутренняя платформа разработки построена вокруг GitLab CE. Для CI используется существующая FastAPI-подсистема CRM, обрабатывающая заявки, мероприятия и назначения волонтеров.

Цель работы — настроить единый вход через Keycloak, внешний Nginx с TLS и ограничениями доступа, CI/CD с постоянным Docker Runner и динамическим Kubernetes Runner, а также мониторинг Nginx.

## 2. Компоненты стенда

Стенд развернут через Docker Compose; динамические задачи выполняются в локальном кластере kind.

| Компонент | Назначение | Адрес / параметры |
|---|---|---|
| GitLab CE 18.11.0 | Репозитории, CI/CD, Container Registry | `https://gitlab.local` |
| Keycloak 26.4.7 | OIDC-провайдер | `https://keycloak.local` |
| Grafana 12.3.0 | Дашборд мониторинга | `https://grafana.local` |
| Nginx | Reverse proxy, TLS, правила доступа | `:80`, `:443` |
| Prometheus 3.5.0 | Сбор метрик | `http://127.0.0.1:9098` |
| Nginx Exporter 1.5.1 | Экспорт `stub_status` | внутренняя сеть, `:9113` |
| Static Runner | Docker executor | `dobrye-ruki-docker` |
| Dynamic Runner | Kubernetes executor в kind | `dobrye-ruki-kubernetes` |
| FastAPI | API CRM для CI | порт контейнера `8080` |

Основные конфигурации: [docker-compose.yml](docker-compose.yml), [docker-compose.kind.yml](docker-compose.kind.yml). Конфигурации сервисов находятся в `src/`. API находится в отдельном репозитории `../dobrye-ruki-api/`; `.gitlab-ci.yml` размещается в корне этого репозитория.

## 3. Инициализация и запуск

### Требования

Необходимы Docker Engine, Docker Compose v2, Git, OpenSSL, curl, Python 3, а для dynamic runner — `kind` и `kubectl`. GitLab CE требует не менее 4 ГБ RAM; для всего стенда желательно 8–12 ГБ или больше.

### Секреты и сертификат

Запустить:

```bash
chmod +x src/scripts/*.sh
./src/scripts/init.sh
```

[init.sh](src/scripts/init.sh) создает локальный `.env`, генерирует OIDC client secrets, формирует runtime realm Keycloak и создает самоподписанный сертификат с SAN для `gitlab.local`, `registry.local`, `keycloak.local` и `grafana.local`.

`.env` и `runtime/` исключены из Git через [.gitignore](.gitignore). Не публиковать `.env`, `runtime/keycloak/volunteer-realm.json`, `runtime/kind/*.kubeconfig` и `runtime/tls/lab10.key`: они содержат секреты, приватные ключи или учетные данные.

В `/etc/hosts` добавлены имена:

```text
127.0.0.1 gitlab.local registry.local keycloak.local grafana.local
```

### Запуск основной инфраструктуры

```bash
docker compose config --quiet
docker compose up -d keycloak gitlab grafana nginx prometheus nginx-exporter
docker compose ps
```

Первичная инициализация GitLab занимает несколько минут. Проверка доступности:

```bash
curl --cacert runtime/tls/lab10.crt https://gitlab.local/-/health
curl --cacert runtime/tls/lab10.crt https://keycloak.local/realms/volunteer/.well-known/openid-configuration
```

Для первоначальной настройки GitLab используется `root` с паролем из локального `.env`. Для проверки SSO используется отдельный Keycloak-пользователь `volunteer`.

## 4. Единый вход через Keycloak (OIDC)

В Keycloak создан realm `volunteer` с отображаемым именем «Добрые руки». Realm — отдельное пространство идентификации с собственными пользователями, клиентами и политиками.

Созданы два confidential OpenID Connect client:

| Client ID | Приложение | Redirect URI |
|---|---|---|
| `gitlab` | GitLab CE | `https://gitlab.local/users/auth/openid_connect/callback` |
| `grafana` | Grafana | `https://grafana.local/login/generic_oauth` |

Client — регистрация приложения в Keycloak: она задает client ID, секрет, тип аутентификации и разрешенные redirect URI. Используется Authorization Code Flow и PKCE (`S256`). Секреты генерируются и подставляются из `.env`, а не хранятся в открытом шаблоне.

Создан тестовый пользователь `volunteer` (`volunteer@dobrye-ruki.local`, «Тестовый Волонтер»). Один и тот же пользователь проверен в GitLab и Grafana.

**Вход в GitLab:** пользователь нажимает Keycloak на странице GitLab; браузер перенаправляется на authorization endpoint realm; Keycloak проверяет логин и пароль и возвращает authorization code на `/users/auth/openid_connect/callback`; GitLab обменивает code на токены, проверяет issuer/подпись и создает сессию.

**Вход в Grafana:** Grafana запускает Generic OAuth и перенаправляет браузер в тот же realm; Keycloak возвращает code на `/login/generic_oauth`; Grafana обменивает code на токен, получает профиль через userinfo endpoint и создает пользователя с ролью Viewer.

Настройки GitLab находятся в [gitlab.rb](src/gitlab/gitlab.rb), шаблон realm — в [volunteer-realm.json](src/keycloak/volunteer-realm.json). Сформированный runtime realm с реальными секретами не коммитить.

## 5. Nginx: TLS и контроль доступа

Nginx принимает запросы и проксирует их к GitLab, Registry, Keycloak и Grafana. TLS завершается на Nginx; backend-сервисы доступны через внутреннюю Docker-сеть. HTTP на порту 80 перенаправляется кодом `301` на HTTPS.

Используется самоподписанный сертификат. В Firefox на Ubuntu может отображаться `Not Secure`, хотя сайт открыт по HTTPS: TLS-шифрование и доверие браузера к издателю сертификата — разные вещи. Самоподписанный сертификат не становится доверенным автоматически. Чтобы убрать предупреждение, его нужно импортировать в хранилище доверенных CA Firefox. Предупреждение не означает, что HTTPS-маршрут не работает.

Конфигурации: [nginx.conf](src/nginx/nginx.conf), [proxy.conf](src/nginx/proxy.conf), [admin.conf](src/nginx/admin.conf).

Настроены три правила:

1. `/admin` разрешен только из сети `172.29.110.0/24`; остальные источники блокируются через `deny all` с ответом `403`.
2. Для `/users/sign_in` установлен rate limit `1r/s`, `burst=3`, `nodelay`; при превышении возвращается `429`.
3. `/stub_status` на публичном GitLab virtual host закрыт (404); статус доступен exporter-у через отдельный внутренний порт `8080`.

Проверка выполняется [check-edge.sh](src/scripts/check-edge.sh). В серии из 15 запросов первые четыре получили `200`, начиная с пятого возвращался `429`. Обычная страница доступна, `/admin` с хоста возвращает `403`.

## 6. CI/CD: static и dynamic runners

В приватном проекте `volunteer/dobrye-ruki-api` зарегистрированы два project runner:

| Runner | Executor | Tag | Параллелизм |
|---|---|---|---:|
| Static Docker Runner | `docker` | `dobrye-ruki-docker` | 1 |
| Dynamic Kubernetes Runner | `kubernetes` | `dobrye-ruki-kubernetes` | 3 |

Регистрация выполняется [register-runner.sh](src/scripts/register-runner.sh) с authentication token формата `glrt-`. Конфигурации: [static.toml](src/runners/static.toml), [dynamic.toml](src/runners/dynamic.toml).

### Распределение задач

- **Dynamic Kubernetes:** `api-compile`, `api-contract-check`, `api-tests`. Это независимые проверки, которые могут идти параллельно; для каждой создается отдельный pod с чистым окружением.
- **Static Docker:** `docker-build`, `publish-image`. Они используют Docker-in-Docker daemon и Registry; постоянный runner с подготовленным daemon упрощает сборку/публикацию.

### Pipeline

CI-файл: [`.gitlab-ci.yml`](../dobrye-ruki-api/.gitlab-ci.yml). Код сервиса: [`main.py`](../dobrye-ruki-api/src/service/main.py), тесты: [`test_api.py`](../dobrye-ruki-api/src/service/tests/test_api.py), Dockerfile: [`Dockerfile`](../dobrye-ruki-api/src/service/Dockerfile).

| Stage | Job | Runner tag | Назначение |
|---|---|---|---|
| `verify` | `api-compile` | `dobrye-ruki-kubernetes` | Компиляция Python и импорт приложения |
| `verify` | `api-contract-check` | `dobrye-ruki-kubernetes` | Проверка OpenAPI-маршрутов |
| `verify` | `api-tests` | `dobrye-ruki-kubernetes` | pytest |
| `package` | `docker-build` | `dobrye-ruki-docker` | Сборка и push commit SHA |
| `publish` | `publish-image` | `dobrye-ruki-docker` | Публикация тега `latest` |

Три проверки `verify` независимы и могут выполняться параллельно. После них собирается образ, затем публикуется `latest`. Используются стандартные переменные GitLab CI для авторизации в Container Registry; пароль передается через stdin.

### Наблюдение

Во время pipeline #10 в namespace `lab10-ci` одновременно работали три pod, каждый в состоянии `2/2 Running`. После завершения pipeline pod были удалены, namespace стал пустым. Static runner продолжал работать как один контейнер.

Pipeline #10 завершился со статусом **Passed** за **2 минуты 53 секунды**. Все пять jobs успешны. Логи подтверждают, что проверки выполнялись на Dynamic Kubernetes Runner, а сборка и публикация — на Static Docker Runner. Docker-образ опубликован в Registry с commit-тегом и `latest`.

Гипотеза подтвердилась: static runner быстро готов к повторной задаче, но занимает ресурсы в простое; dynamic runner требует времени на запуск pod, зато дает чистое окружение, изоляцию и масштабирование под параллельную нагрузку.

## 7. Мониторинг Nginx

Для мониторинга выбран Nginx. Его `stub_status` доступен на внутреннем порту `8080`; [nginx-prometheus-exporter](https://github.com/nginx/nginx-prometheus-exporter) преобразует данные в метрики Prometheus. Prometheus опрашивает exporter каждые 10 секунд по [prometheus.yml](src/monitoring/prometheus/prometheus.yml).

Дашборд Grafana «Добрые руки — Nginx edge» содержит:

- `up{job="nginx"}` — доступность exporter-а;
- `rate(nginx_http_requests_total{job="nginx"}[1m])` — запросы в секунду;
- `nginx_connections_active` — активные соединения;
- `nginx_connections_reading`, `writing`, `waiting` — состояния соединений.

Для алертинга выбраны три правила из [alerts.yml](src/monitoring/prometheus/alerts.yml):

| Правило | Условие | Назначение |
|---|---|---|
| `NginxExporterUnavailable` | `up == 0` или метрика отсутствует 1 минуту | Потеря метрик из-за недоступности Nginx/exporter; теряется наблюдаемость. |
| `NginxHighRequestRate` | Более 25 запросов/с в течение 2 минут | Всплеск нагрузки или сканирование; возможны задержки и исчерпание ресурсов. |
| `NginxHighActiveConnections` | Более 100 активных соединений 2 минуты | Накопление соединений и потенциальная перегрузка edge. |

На момент фиксации все три правила имели статус `INACTIVE`: условия срабатывания не выполнялись. Пороги учебные и должны подбираться по фактическому профилю нагрузки.

## 8. Структура проекта

```text
lab10/
├── docker-compose.yml
├── docker-compose.kind.yml
├── .env.example
├── .gitignore
├── README.md
├── report.md
├── src/
│   ├── gitlab/gitlab.rb
│   ├── keycloak/volunteer-realm.json
│   ├── nginx/{nginx.conf,proxy.conf,admin.conf}
│   ├── runners/{static.toml,dynamic.toml,kind.yml,kind-gitlab.yml}
│   ├── monitoring/
│   │   ├── prometheus/{prometheus.yml,alerts.yml}
│   │   └── grafana/{provisioning,dashboards/dobrye-ruki-nginx.json}
│   └── scripts/{init.sh,setup-kind.sh,register-runner.sh,check-auth.sh,check-edge.sh}
└── runtime/                 # секреты и локальные runtime-файлы; не коммитить

../dobrye-ruki-api/
├── .gitlab-ci.yml
└── src/service/
    ├── Dockerfile
    ├── main.py
    ├── requirements.txt
    └── tests/test_api.py
```

## 9. Остановка

Остановка контейнеров с сохранением volumes:

```bash
docker compose -f docker-compose.yml -f docker-compose.kind.yml --profile ci down
kind delete cluster --name lab10
```

Полное удаление volumes удалит данные GitLab, Keycloak, Grafana и Prometheus:

```bash
docker compose --profile ci down -v
```

Не выполнять `down -v`, если требуется сохранить состояние стенда.

