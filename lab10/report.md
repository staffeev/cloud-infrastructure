# Лабораторная работа № 10 — Внутренний GitLab команды: единый вход, nginx-рубеж и раннеры

## 1. Предметная область и задача

В качестве предметной области выбрана CRM-система университета ИТМО «Добрые руки», предназначенная для управления волонтерской деятельностью. Для организации разработки развернута внутренняя платформа на базе GitLab Community Edition. GitLab используется как центр хранения исходного кода, выполнения CI/CD и публикации Docker-образов.

Доступ к GitLab и Grafana организован через единый провайдер идентификации Keycloak. Перед сервисами установлен Nginx, который выполняет reverse proxy, TLS-терминацию и ограничение доступа. Для сравнения типов исполнителей CI зарегистрированы постоянный Docker Runner и динамический Kubernetes Runner.

В качестве приложения для CI используется существующая FastAPI-подсистема CRM. Она реализует учебные сценарии учета заявок, мероприятий и назначений волонтеров. Код не переписывался специально для лабораторной: пайплайн собирает сервис из отдельного репозитория `dobrye-ruki-api`.

Цель работы — настроить единый вход GitLab и Grafana по OIDC, защитить GitLab внешним Nginx, сравнить static и dynamic runners на задачах собственного сервиса и организовать мониторинг одной из систем платформы.

## 2. Архитектура стенда

### 2.1. Состав компонентов

Стенд развернут с помощью Docker Compose. Для динамических CI-задач дополнительно создан локальный Kubernetes-кластер kind с одним узлом.

| Компонент | Версия / тип | Назначение |
|---|---|---|
| GitLab CE | 18.11.0 | Репозитории, CI/CD, встроенный Container Registry |
| Keycloak | 26.4.7 | OIDC-провайдер и единое пространство пользователей |
| Grafana | 12.3.0 | Визуализация метрик Nginx |
| Nginx | reverse proxy | TLS-терминация, проксирование и контроль доступа |
| Prometheus | 3.5.0 | Сбор метрик и вычисление alert rules |
| Nginx Prometheus Exporter | 1.5.1 | Экспорт `stub_status` |
| Static Runner | Docker executor | Сборка и публикация Docker-образа |
| Dynamic Runner | Kubernetes executor | Выполнение проверок в отдельных pod |
| kind | Kubernetes v1.34.0 | Локальный кластер для dynamic runner |
| FastAPI | Python 3.12 | API CRM, проверяемое CI |

Основные адреса:

| Сервис | Адрес |
|---|---|
| GitLab | `https://gitlab.local` |
| Container Registry | `https://registry.local` |
| Keycloak | `https://keycloak.local` |
| Grafana | `https://grafana.local` |
| Prometheus | `http://127.0.0.1:9098` |

Основная конфигурация находится в [docker-compose.yml](docker-compose.yml), дополнительная конфигурация сети для kind — в [docker-compose.kind.yml](docker-compose.kind.yml).

### 2.2. Схема взаимодействия

```mermaid
flowchart TB
    USER[Пользователь] --> NGINX[Nginx: TLS :443 / redirect :80]
    NGINX --> GL[GitLab CE]
    NGINX --> KC[Keycloak]
    NGINX --> GF[Grafana]
    GL --> REG[GitLab Container Registry]
    KC -->|OIDC| GL
    KC -->|OIDC| GF

    subgraph CI[CI/CD]
      GL --> STATIC[Static Runner: Docker]
      GL --> DYNAMIC[Dynamic Runner: Kubernetes]
      DYNAMIC --> PODS[Временные job pods в kind]
      STATIC --> DIND[Docker-in-Docker]
      DIND --> REG
    end

    NGINX --> STUB[stub_status]
    STUB --> EXP[Nginx Exporter]
    EXP --> PROM[Prometheus]
    PROM --> GF
```

Nginx является внешней точкой входа для GitLab, Registry, Keycloak и Grafana. TLS завершается на Nginx, а внутренние сервисы взаимодействуют с ним через Docker-сеть. Prometheus получает метрики от Nginx Exporter, Grafana использует Prometheus как источник данных.

## 3. Подготовка окружения и запуск

### 3.1. Требования к ресурсам

Self-hosted GitLab CE требователен к оперативной памяти. Для GitLab выделено не менее 4 ГБ RAM; с учетом Keycloak, Grafana, Prometheus, Docker-in-Docker и kind желательно иметь 8–12 ГБ и более.

Использованы Docker Engine, Docker Compose v2, Git, OpenSSL, curl, Python 3, kind и kubectl. Для динамического раннера необходим локальный Kubernetes-кластер.

### 3.2. Инициализация конфигурации

Перед запуском выполнена команда:

```bash
./src/scripts/init.sh
```

Скрипт [init.sh](src/scripts/init.sh):

- создает локальный `.env` на основе `.env.example`;
- генерирует случайные значения OIDC client secrets;
- сохраняет пароли сервисов в локальном `.env`;
- формирует runtime JSON realm Keycloak с подставленными значениями;
- создает самоподписанный TLS-сертификат с SAN для `gitlab.local`, `registry.local`, `keycloak.local` и `grafana.local`.

`.env` имеет ограниченные права доступа и исключен из Git. Каталог `runtime/` также добавлен в `.gitignore`, поскольку содержит приватный TLS-ключ, сформированный realm с секретами и kubeconfig. Значения паролей и client secrets в отчет не включаются.

Для разрешения локальных доменных имен в `/etc/hosts` добавлена запись:

```text
127.0.0.1 gitlab.local registry.local keycloak.local grafana.local
```

### 3.3. Запуск инфраструктуры

Основные сервисы запущены командой:

```bash
docker compose up -d keycloak gitlab grafana nginx prometheus nginx-exporter
```

Состояние контейнеров проверялось через `docker compose ps`. Для GitLab использовался health endpoint, для Keycloak — discovery endpoint OIDC. Первоначальный запуск GitLab занимает несколько минут.

![Запуск сервисов и подготовка kind-кластера](screenshots/i15.png)

## 4. Единый вход в GitLab и Grafana через Keycloak

### 4.1. Realm и его назначение

В Keycloak создан realm `volunteer` с отображаемым именем «Добрые руки». Realm — отдельное пространство идентификации, внутри которого хранятся пользователи, клиенты приложений, роли и настройки аутентификации.

В realm создан один тестовый пользователь:

| Username | Email | Имя | Фамилия |
|---|---|---|---|
| `volunteer` | `volunteer@dobrye-ruki.local` | Тестовый | Волонтер |

![Список пользователей realm «Добрые руки»](screenshots/i4.png)

### 4.2. Клиенты GitLab и Grafana

Client — регистрация приложения в Keycloak. Она задает идентификатор приложения, тип аутентификации, секрет и разрешенные адреса возврата (redirect URI).

В realm зарегистрированы два confidential OpenID Connect client:

| Параметр | GitLab | Grafana |
|---|---|---|
| Client ID | `gitlab` | `grafana` |
| Тип | OpenID Connect, confidential | OpenID Connect, confidential |
| Root URL | `https://gitlab.local` | `https://grafana.local` |
| Redirect URI | `https://gitlab.local/users/auth/openid_connect/callback` | `https://grafana.local/login/generic_oauth` |
| Web origin | `https://gitlab.local` | `https://grafana.local` |

Для обоих клиентов включен Authorization Code Flow и PKCE с методом `S256`; implicit flow и direct access grants отключены. Секреты генерируются скриптом и передаются в runtime-конфигурацию из `.env`.

![Список клиентов realm](screenshots/i1.png)

![Параметры OIDC клиента GitLab](screenshots/i2.png)

![Параметры OIDC клиента Grafana](screenshots/i3.png)

Шаблон realm находится в [src/keycloak/volunteer-realm.json](src/keycloak/volunteer-realm.json). Runtime realm с фактическими секретами не коммитится.

### 4.3. Как GitLab доверяет Keycloak

В GitLab включен OmniAuth OpenID Connect provider. Его настройки находятся в [src/gitlab/gitlab.rb](src/gitlab/gitlab.rb).

GitLab использует issuer `https://keycloak.local/realms/volunteer`, discovery, `response_type: code`, `client_auth_method: basic`, `uid_field: sub`, PKCE и точный callback URL `https://gitlab.local/users/auth/openid_connect/callback`.

GitLab доверяет Keycloak после проверки полученных токенов, issuer и подписи, а не просто на основании перехода на страницу Keycloak. Для server-to-server TLS-соединения сертификат локального CA устанавливается в trusted-certs GitLab.

### 4.4. Как Grafana доверяет Keycloak

В Grafana включен Generic OAuth. Authorization, token и userinfo endpoint указывают на realm `volunteer`; client ID — `grafana`, redirect URI — `/login/generic_oauth`.

После получения токена Grafana получает профиль пользователя через userinfo endpoint. В конфигурации задана роль `Viewer`; локальная форма входа и Basic Auth отключены.

### 4.5. Последовательность входа и проверка

При входе в GitLab выполняются следующие шаги:

1. Пользователь открывает `https://gitlab.local`.
2. На странице входа выбирает кнопку **Keycloak**.
3. Браузер перенаправляется на authorization endpoint Keycloak.
4. Пользователь вводит логин и пароль.
5. Keycloak проверяет учетные данные и возвращает браузер на callback GitLab с authorization code.
6. GitLab обменивает code на токены, проверяет их и получает профиль пользователя.
7. GitLab создает сессию пользователя.

![Страница входа GitLab с кнопкой Keycloak](screenshots/i5.png)

После входа в GitLab отображается профиль «Тестовый Волонтер»:

![Профиль пользователя GitLab после OIDC-входа](screenshots/i6.png)

При входе в Grafana она запускает Generic OAuth и перенаправляет браузер в тот же realm. Keycloak возвращает authorization code на `/login/generic_oauth`; Grafana обменивает его на токены, получает профиль через userinfo endpoint и создает сессию.

![Страница входа Grafana с Keycloak](screenshots/i7.png)

Профиль Grafana содержит тот же username, имя и email, синхронизированные через Generic OAuth:

![Профиль Grafana после входа через Keycloak](screenshots/i8.png)

Таким образом, один пользователь Keycloak успешно использован для входа в GitLab и Grafana, а не локальные учетные записи этих инструментов.

## 5. Nginx как внешний рубеж GitLab

### 5.1. Reverse proxy и TLS-терминация

Nginx принимает внешние запросы и проксирует их к GitLab, Registry, Keycloak и Grafana. Конфигурация находится в [src/nginx/nginx.conf](src/nginx/nginx.conf), общие заголовки reverse proxy — в [src/nginx/proxy.conf](src/nginx/proxy.conf).

Порт 80 используется для перенаправления на HTTPS. При обращении к `http://gitlab.local/users/sign_in` Nginx возвращает `301 Moved Permanently` с `Location: https://gitlab.local/users/sign_in`.

![Проверка HTTP → HTTPS в DevTools](screenshots/i12.png)

TLS завершается на Nginx. Для локальных доменов создан самоподписанный сертификат с SAN.

**Особенность Firefox.** В Firefox на Ubuntu страницы могут отображаться как `Not Secure`, несмотря на использование HTTPS. TLS-шифрование соединения и доверие браузера к издателю сертификата — разные свойства. Самоподписанный сертификат не считается доверенным автоматически; для снятия предупреждения его нужно импортировать в хранилище доверенных центров сертификации Firefox. Предупреждение браузера не означает, что HTTPS-маршрут не работает: запросы по HTTPS и редирект были проверены.

### 5.2. Ограничение административной зоны

Для `/admin` настроено ограничение по IP-сети. В [src/nginx/admin.conf](src/nginx/admin.conf) разрешена только сеть `172.29.110.0/24`, остальные источники блокируются директивой `deny all`.

Это снижает доступность административной поверхности GitLab для обычных пользователей и внешних источников. Запрос к `https://gitlab.local/admin` с хоста завершился `403 Forbidden`; на странице отображается подпись Nginx.

![Запрет доступа к административной зоне GitLab](screenshots/i9.png)

Ограничение Nginx дополняет встроенную модель ролей GitLab: пользователь `volunteer` не является администратором. Сетевое правило блокирует запрос еще на уровне reverse proxy.

### 5.3. Rate limiting страницы входа

Для `/users/sign_in` в `nginx.conf` создана зона `gitlab_login` с ограничением `1r/s`. Параметры `burst=3` и `nodelay` разрешают кратковременный всплеск до трех дополнительных запросов, после чего избыточные запросы отклоняются. Статус отказа — `429`.

Для проверки выполнен цикл из 15 запросов:

```bash
for i in {1..15}; do
  curl -sk -o /dev/null \
    -w "Request $i: HTTP %{http_code}\\n" \
    https://gitlab.local/users/sign_in
done
```

Фактический результат:

| Запросы | HTTP-код |
|---|---:|
| 1–4 | `200` |
| 5–15 | `429` |

Таким образом, начиная с пятого запроса Nginx возвращал `429 Too Many Requests`.

![Результаты серии запросов к странице входа](screenshots/i10.png)

![Страница 429 Too Many Requests и DevTools](screenshots/i11.png)

Rate limiting затрудняет массовый перебор паролей и ограничивает интенсивность запросов с одного IP. Он не заменяет MFA и механизмы защиты учетных записей, но уменьшает нагрузку от автоматизированных попыток входа.

### 5.4. Сокрытие служебного endpoint

Публичный virtual host GitLab не предоставляет `/stub_status`: для него возвращается `404`. Сам Nginx status слушает отдельный внутренний порт `8080`, доступный exporter-у через Docker-сеть. Поэтому служебная статистика не опубликована на внешнем интерфейсе GitLab.

### 5.5. Итог проверки

Проверки подтвердили:

- обычная страница входа GitLab открывается с кодом `200`;
- HTTP-запрос перенаправляется на HTTPS кодом `301`;
- запрос к `/admin` с хоста блокируется кодом `403`;
- частые запросы к `/users/sign_in` приводят к ответам `429`;
- `stub_status` закрыт на публичном virtual host.

## 6. CI/CD: статические и динамические раннеры

### 6.1. Проект и сервис

В GitLab создан приватный проект `dobrye-ruki-api` в namespace `volunteer`.

![Создание приватного проекта dobrye-ruki-api](screenshots/i13.png)

В pipeline используется FastAPI API CRM. Основные файлы отдельного репозитория:

- [src/service/main.py](../dobrye-ruki-api/src/service/main.py) — приложение FastAPI;
- [src/service/requirements.txt](../dobrye-ruki-api/src/service/requirements.txt) — зависимости;
- [src/service/Dockerfile](../dobrye-ruki-api/src/service/Dockerfile) — сборка образа;
- [src/service/tests/test_api.py](../dobrye-ruki-api/src/service/tests/test_api.py) — тесты API;
- [.gitlab-ci.yml](../dobrye-ruki-api/.gitlab-ci.yml) — pipeline.

Приложение содержит маршруты проверки состояния, создания и просмотра заявок, мероприятий и назначений волонтеров. Данные хранятся в памяти процесса: задача лабораторной — проверить CI и сборку сервиса, а не эксплуатацию с постоянной БД.

### 6.2. Регистрация static runner

Первым зарегистрирован постоянно работающий GitLab Runner с Docker executor. Он запускается как сервис `runner-static`. Для сборки используется отдельный Docker-in-Docker daemon `build-docker`, состояние которого проверяется healthcheck-ом.

Регистрация:

```bash
docker compose --profile ci up -d build-docker runner-static
./src/scripts/register-runner.sh static
```

Runner зарегистрирован как `dobrye-ruki-static`, версия GitLab Runner — 18.11.0. Тег — `dobrye-ruki-docker`, executor — `docker`, параллелизм ограничен одной задачей. Конфигурация: [src/runners/static.toml](src/runners/static.toml).

![Запуск и регистрация static Docker Runner](screenshots/i14.png)

### 6.3. Регистрация dynamic runner

Для динамического раннера создан локальный кластер kind. Конфигурация кластера находится в [src/runners/kind.yml](src/runners/kind.yml), манифесты namespace, ServiceAccount и RBAC — в [src/runners/kind-gitlab.yml](src/runners/kind-gitlab.yml).

Подготовка кластера:

```bash
./src/scripts/setup-kind.sh
```

Запуск и регистрация:

```bash
docker compose -f docker-compose.yml -f docker-compose.kind.yml \
  --profile ci up -d runner-dynamic
./src/scripts/register-runner.sh dynamic
```

Runner зарегистрирован как `dobrye-ruki-dynamic`, executor — `kubernetes`, тег — `dobrye-ruki-kubernetes`. В конфигурации задан namespace `lab10-ci` и параллелизм до трех jobs. Для каждой задачи Kubernetes executor создает отдельный pod. Конфигурация: [src/runners/dynamic.toml](src/runners/dynamic.toml).

![Создание kind-кластера и регистрация dynamic runner](screenshots/i15.png)

Оба раннера отображаются в настройках CI/CD проекта в состоянии Online:

![Два зарегистрированных project runner](screenshots/i16.png)

### 6.4. Распределение задач и обоснование до запуска

До запуска pipeline задачи были распределены следующим образом:

| Тип раннера | Задачи | Обоснование |
|---|---|---|
| Dynamic Kubernetes | `api-compile`, `api-contract-check`, `api-tests` | Независимые проверки могут выполняться параллельно. Для каждой job создается отдельный pod с чистым окружением; ресурсы выделяются под текущую нагрузку. |
| Static Docker | `docker-build`, `publish-image` | Сборка и публикация используют Docker daemon и доступ к Registry. Постоянный runner с подготовленным Docker-in-Docker daemon упрощает эти операции. |

Статический раннер постоянно запущен и занимает ресурсы даже в отсутствие задач, но готов принять job без создания нового pod. Динамический раннер требует времени на планирование и запуск pod, однако обеспечивает изоляцию и масштабирование под несколько одновременно выполняемых задач.

### 6.5. Структура pipeline

В [.gitlab-ci.yml](../dobrye-ruki-api/.gitlab-ci.yml) определены три стадии:

1. `verify` — проверка Python-кода и API;
2. `package` — сборка Docker-образа;
3. `publish` — публикация образа с тегом `latest`.

Всего pipeline содержит пять jobs:

| Стадия | Job | Runner tag | Назначение |
|---|---|---|---|
| `verify` | `api-compile` | `dobrye-ruki-kubernetes` | Компиляция Python и импорт приложения |
| `verify` | `api-contract-check` | `dobrye-ruki-kubernetes` | Проверка основных OpenAPI-маршрутов |
| `verify` | `api-tests` | `dobrye-ruki-kubernetes` | Запуск pytest |
| `package` | `docker-build` | `dobrye-ruki-docker` | Сборка и push образа с commit SHA |
| `publish` | `publish-image` | `dobrye-ruki-docker` | Публикация тега `latest` |

Три задачи стадии `verify` независимы и могут выполняться параллельно. Следующая стадия начинается после успешного завершения проверок. `publish-image` зависит от `docker-build`.

Для доступа к Registry используются стандартные переменные GitLab CI (`CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, `CI_REGISTRY`, `CI_REGISTRY_IMAGE`). Пароль передается в `docker login` через stdin.

### 6.6. Наблюдение за динамическими pod

Во время pipeline #10 в namespace `lab10-ci` одновременно находились три pod:

| Pod | READY | STATUS | Возраст на момент снимка |
|---|---:|---|---:|
| `runner-tp1lvz-wx-project-1-concurrent-0-4hkdvbv8` | `2/2` | Running | 54 s |
| `runner-tp1lvz-wx-project-1-concurrent-1-aebkbo6h` | `2/2` | Running | 53 s |
| `runner-tp1lvz-wx-project-1-concurrent-2-lm4vcisu` | `2/2` | Running | 53 s |

Все три pod находились на узле `lab10-control-plane`, имели по два готовых контейнера и были созданы Dynamic Kubernetes Runner для параллельного выполнения jobs.

![Три одновременно работающих pod dynamic runner](screenshots/i17.png)

В интерфейсе GitLab pipeline #10 имел статус Running. На стадии `verify` одновременно выполнялись `api-compile`, `api-contract-check` и `api-tests`; задачи сборки и публикации ожидали завершения предыдущей стадии.

![Pipeline #10 во время выполнения](screenshots/i18.png)

После завершения pipeline команда `kubectl get pods -n lab10-ci -o wide` вернула `No resources found`: временные pod были удалены.

![Namespace lab10-ci после завершения pipeline](screenshots/i19.png)

### 6.7. Проверка jobs и публикации образа

Pipeline #10 завершился со статусом **Passed**. Общее время выполнения составило **2 минуты 53 секунды**, ожидание в очереди — 2 секунды. Все пять jobs завершились успешно.

![Успешный pipeline #10](screenshots/i20.png)

Логи отдельных jobs подтверждают распределение по типам раннеров:

- `api-compile`, `api-contract-check` и `api-tests` выполнялись на Dynamic Kubernetes Runner с тегом `dobrye-ruki-kubernetes`;
- `docker-build` и `publish-image` выполнялись на Static Docker Runner с тегом `dobrye-ruki-docker`.

В логе `api-compile` приложение успешно импортируется и выводит название `Добрые руки — Volunteer CRM API`:

![Лог проверки компиляции и импорта API](screenshots/i22.png)

Проверка OpenAPI-контракта завершилась сообщением `OpenAPI contract OK`:

![Лог проверки OpenAPI-контракта](screenshots/i23.png)

В тестовой задаче pytest обнаружил четыре теста. Все четыре завершились со статусом `PASSED`; итог — `4 passed`, одно предупреждение deprecation:

![Результат pytest: четыре успешных теста](screenshots/i24.png)

На стадии `package` Docker-образ был собран и отправлен в Registry с тегом commit SHA. В логе видны завершение сборки и digest опубликованного образа:

![Сборка и push Docker-образа](screenshots/i25.png)

На стадии `publish` образ был получен из Registry, помечен тегом `latest` и отправлен повторно. Слои уже существовали в Registry, push завершился успешно:

![Публикация образа с тегом latest](screenshots/i26.png)

### 6.8. Проверка постоянной работы static runner

После завершения pipeline контейнер `runner-static` продолжал работать. В выводе `docker ps` он находился в состоянии `Up 7 minutes`.

![Static runner остается запущенным после завершения задач](screenshots/i21.png)

Таким образом, dynamic runner создал отдельные pod под параллельные jobs, а после выполнения удалил их; static runner остался постоянно работающим контейнером.

### 6.9. Вывод по сравнению static и dynamic

Исходная гипотеза подтвердилась.

**Статический раннер** выгоден для повторяющихся задач, которым требуется заранее подготовленная инфраструктура, например Docker daemon для сборки и публикации образов. Он быстро готов к следующей задаче, но постоянно занимает память и другие ресурсы даже во время простоя. В данном стенде static runner ограничен одной одновременной job.

**Динамический раннер** удобен для независимых проверок, которые могут выполняться параллельно и не требуют постоянного состояния. Он запускает pod под задачу и удаляет его после завершения, поэтому окружения изолированы и не простаивают между pipeline. Недостаток — дополнительная задержка на планирование и создание pod, а также необходимость поддерживать Kubernetes-кластер.

В данном проекте распределение оказалось практичным: проверки кода и API выполнялись на динамических раннерах параллельно, а Docker build/push — на постоянном Docker runner. При росте числа проверок dynamic-подход позволяет увеличивать параллелизм в рамках лимитов, тогда как static-подход требует дополнительных постоянно работающих исполнителей.

## 7. Мониторинг Nginx

### 7.1. Архитектура мониторинга

Для мониторинга выбрана система Nginx, поскольку она является внешним рубежом платформы: через нее проходят запросы к GitLab, Keycloak, Grafana и Container Registry. Недоступность или перегрузка Nginx может сделать недоступными сразу несколько компонентов.

Nginx предоставляет статистику через `stub_status`, который слушает внутренний порт `8080`. Nginx Prometheus Exporter опрашивает этот endpoint и преобразует данные в формат Prometheus. Prometheus выполняет scrape каждые 10 секунд согласно [src/monitoring/prometheus/prometheus.yml](src/monitoring/prometheus/prometheus.yml).

Prometheus Target `nginx` отображался в состоянии **UP**: exporter был доступен, последний scrape выполнялся успешно.

![Prometheus Target nginx в состоянии UP](screenshots/i27.png)

### 7.2. Дашборд Grafana и метрики

В Grafana создан дашборд «Добрые руки — Nginx edge». Интервал обновления — 10 секунд, временной диапазон — последние 15 минут.

На дашборде представлены четыре панели:

1. **Доступность exporter-а** — `up{job="nginx"}`. Значение `1` означает, что Prometheus успешно получает метрики.
2. **HTTP-запросы в секунду** — `rate(nginx_http_requests_total{job="nginx"}[1m])`. Показывает интенсивность входящего потока.
3. **Активные соединения** — `nginx_connections_active`. Показывает текущую одновременную нагрузку.
4. **Состояния соединений** — `nginx_connections_reading`, `nginx_connections_writing`, `nginx_connections_waiting`. Позволяют понять, сколько соединений читают запрос, отправляют ответ или ожидают.

На зафиксированном дашборде доступность exporter-а равна `1`. Частота запросов менялась приблизительно от 1 до 2,5 запросов в секунду. Число активных соединений находилось примерно в диапазоне 5–12. Reading оставался около нуля, writing — преимущественно 2–4, waiting — примерно 2–8.

![Дашборд Grafana «Добрые руки — Nginx edge»](screenshots/i29.png)

### 7.3. Три метрики для алертинга

Правила находятся в [src/monitoring/prometheus/alerts.yml](src/monitoring/prometheus/alerts.yml).

#### 7.3.1. NginxExporterUnavailable

```promql
up{job="nginx"} == 0 or absent(up{job="nginx"})
```

Условие действует в течение одной минуты. Алерт обнаруживает отсутствие метрик exporter-а: причиной может быть остановка Nginx, exporter-а или проблема сетевого взаимодействия. Это критично для наблюдаемости: при недоступном exporter-е мониторинг перестает получать сведения о состоянии Nginx.

#### 7.3.2. NginxHighRequestRate

```promql
rate(nginx_http_requests_total{job="nginx"}[1m]) > 25
```

Условие должно сохраняться две минуты. Алерт обнаруживает слишком высокую частоту запросов — возможный всплеск пользовательской нагрузки, автоматическое сканирование или иной аномальный трафик. Это может привести к росту задержек и исчерпанию ресурсов Nginx или backend-сервисов.

#### 7.3.3. NginxHighActiveConnections

```promql
nginx_connections_active{job="nginx"} > 100
```

Условие должно сохраняться две минуты. Алерт обнаруживает большое количество одновременных активных соединений. Рост показателя может свидетельствовать о накоплении запросов, медленных клиентах или перегрузке прокси, что ухудшает время ответа и доступность.

### 7.4. Проверка alert rules

Все три правила загружены Prometheus в группу `dobroe-ruki-nginx`. На момент создания скриншота группа отображалась со статусом `INACTIVE (3)`: правила присутствовали, но условия срабатывания не выполнялись.

![Группа alert rules Nginx в Prometheus](screenshots/i28.png)

Пороговые значения 25 запросов в секунду и 100 активных соединений выбраны для учебной демонстрации. Для реальной системы их следует подбирать по штатному профилю нагрузки и целевым показателям доступности.

## 8. Структура проекта и конфигурационные файлы

### 8.1. Инфраструктура и OIDC

- [docker-compose.yml](docker-compose.yml) — основные сервисы и сети;
- [docker-compose.kind.yml](docker-compose.kind.yml) — подключение kind-кластера;
- [src/gitlab/gitlab.rb](src/gitlab/gitlab.rb) — GitLab OmniAuth OIDC;
- [src/keycloak/volunteer-realm.json](src/keycloak/volunteer-realm.json) — шаблон realm и клиентов;
- [src/scripts/init.sh](src/scripts/init.sh) — локальные секреты, сертификат и runtime realm.

### 8.2. Nginx и мониторинг

- [src/nginx/nginx.conf](src/nginx/nginx.conf) — virtual hosts, TLS, reverse proxy и rate limiting;
- [src/nginx/proxy.conf](src/nginx/proxy.conf) — proxy headers;
- [src/nginx/admin.conf](src/nginx/admin.conf) — allow/deny для `/admin`;
- [src/monitoring/prometheus/prometheus.yml](src/monitoring/prometheus/prometheus.yml) — scrape-конфигурация;
- [src/monitoring/prometheus/alerts.yml](src/monitoring/prometheus/alerts.yml) — три alert rules;
- [src/monitoring/grafana/dashboards/dobrye-ruki-nginx.json](src/monitoring/grafana/dashboards/dobrye-ruki-nginx.json) — дашборд.

### 8.3. Раннеры и Kubernetes

- [src/runners/static.toml](src/runners/static.toml) — Docker executor;
- [src/runners/dynamic.toml](src/runners/dynamic.toml) — Kubernetes executor;
- [src/runners/kind.yml](src/runners/kind.yml) — конфигурация kind;
- [src/runners/kind-gitlab.yml](src/runners/kind-gitlab.yml) — namespace, ServiceAccount и RBAC;
- [src/scripts/setup-kind.sh](src/scripts/setup-kind.sh) — создание кластера и сетевой связности;
- [src/scripts/register-runner.sh](src/scripts/register-runner.sh) — регистрация раннеров.

### 8.4. Код API и CI

- [src/service/main.py](src/service/main.py);
- [src/service/requirements.txt](src/service/requirements.txt);
- [src/service/Dockerfile](src/service/Dockerfile);
- [src/service/tests/test_api.py](src/service/tests/test_api.py);
- [.gitlab-ci.yml](.gitlab-ci.yml).

## 9. Вывод

В ходе лабораторной работы развернута внутренняя платформа разработки CRM «Добрые руки» на базе GitLab CE. Для GitLab и Grafana настроен единый вход через Keycloak по OpenID Connect. Один тестовый пользователь успешно прошел аутентификацию в обоих инструментах.

Перед GitLab установлен Nginx, выполняющий TLS-терминацию и reverse proxy. Настроены перенаправление HTTP на HTTPS, ограничение доступа к `/admin`, rate limiting страницы входа и закрытие служебного endpoint `stub_status`. Проверки подтвердили ответы `301`, `403` и `429` в соответствующих сценариях.

Для CI/CD зарегистрированы два типа раннеров: постоянный Docker Runner и динамический Kubernetes Runner на базе kind. Пайплайн из пяти jobs успешно проверил API, собрал Docker-образ и опубликовал его во встроенный Container Registry GitLab. Во время выполнения трех проверок одновременно существовали три Kubernetes pod; после завершения они были удалены. Static runner при этом оставался запущенным. Эксперимент подтвердил, что динамический исполнитель удобен для параллельных изолированных проверок, а статический — для повторяющихся задач сборки и публикации с заранее подготовленным Docker daemon.

Для Nginx настроен мониторинг через `stub_status`, Nginx Exporter, Prometheus и Grafana. Создан дашборд с показателями доступности exporter-а, интенсивности запросов, активных соединений и состояний соединений. Добавлены три alert rules для обнаружения потери метрик, аномально высокой частоты запросов и большого числа активных соединений.

Таким образом, выполнены основные этапы построения внутренней платформы разработки: единая аутентификация, внешний сетевой рубеж, CI/CD с двумя типами раннеров и мониторинг инфраструктурного компонента.
