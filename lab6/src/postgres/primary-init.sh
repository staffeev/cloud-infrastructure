#!/usr/bin/env bash
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=rep_user="$REPLICATION_USER" \
  --set=rep_password="$REPLICATION_PASSWORD" \
  --set=app_user="$APP_DB_USER" \
  --set=app_password="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE :"rep_user" WITH REPLICATION LOGIN PASSWORD :'rep_password';
CREATE ROLE :"app_user" WITH LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE volunteer_crm TO :"app_user";
GRANT USAGE, CREATE ON SCHEMA public TO :"app_user";
GRANT pg_monitor TO :"app_user";
SQL
