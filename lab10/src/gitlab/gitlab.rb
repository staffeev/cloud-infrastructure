# Все секреты читаются из окружения контейнера; значения не хранятся в репозитории.
external_url 'https://gitlab.local'
gitlab_rails['initial_root_password'] = ENV.fetch('GITLAB_ROOT_PASSWORD')

# Registry слушает только внутреннюю сеть; внешний доступ идёт через отдельный nginx :5050.
registry_external_url 'https://gitlab.local:5050'
registry['registry_http_addr'] = '0.0.0.0:5000'
registry_nginx['enable'] = false

nginx['listen_port'] = 80
nginx['listen_https'] = false
nginx['redirect_http_to_https'] = false

gitlab_rails['gitlab_shell_ssh_port'] = ENV.fetch('GITLAB_SSH_PORT', '2222').to_i
gitlab_rails['trusted_proxies'] = ['172.31.10.0/24']

# OIDC: GitLab обращается к Keycloak по Docker DNS alias keycloak.local.
gitlab_rails['omniauth_enabled'] = true
gitlab_rails['omniauth_allow_single_sign_on'] = ['openid_connect']
gitlab_rails['omniauth_block_auto_created_users'] = false
gitlab_rails['omniauth_auto_link_user'] = ['openid_connect']
gitlab_rails['omniauth_providers'] = [
  {
    name: 'openid_connect',
    label: 'Войти через Keycloak',
    args: {
      name: 'openid_connect',
      scope: ['openid', 'profile', 'email'],
      response_type: 'code',
      issuer: 'http://keycloak.local:8081/realms/volunteer',
      discovery: true,
      client_auth_method: 'query',
      uid_field: 'preferred_username',
      pkce: true,
      client_options: {
        identifier: 'gitlab',
        secret: ENV.fetch('KEYCLOAK_GITLAB_CLIENT_SECRET'),
        redirect_uri: 'https://gitlab.local/users/auth/openid_connect/callback'
      }
    }
  }
]

# Встроенные метрики GitLab не используются в этой работе: мониторится nginx-рубеж.
prometheus_monitoring['enable'] = false
gitlab_exporter['enable'] = false

gitlab_rails['gitlab_default_projects_features_container_registry'] = true
gitlab_rails['gitlab_default_projects_features_builds'] = true
gitlab_rails['gitlab_signup_enabled'] = false
gitlab_rails['gitlab_email_enabled'] = false

# Ресурсосбережение для учебного стенда.
puma['worker_processes'] = 2
sidekiq['max_concurrency'] = 10
gitaly['ruby_max_rss'] = 300_000_000
