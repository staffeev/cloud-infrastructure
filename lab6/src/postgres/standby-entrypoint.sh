#!/usr/bin/env bash
set -e

if [ "${DB_ROLE:-primary}" = "standby" ]; then
  : "${UPSTREAM_HOST:?UPSTREAM_HOST is required for standby}"
  export PGPASSWORD="${REPLICATION_PASSWORD:?REPLICATION_PASSWORD is required}"
  mkdir -p "$PGDATA"
  if [ -z "$(ls -A "$PGDATA" 2>/dev/null)" ]; then
    echo "[standby] waiting for upstream ${UPSTREAM_HOST}..."
    until pg_isready -h "$UPSTREAM_HOST" -p 5432 -U "${POSTGRES_USER:-postgres}" >/dev/null 2>&1; do sleep 2; done
    echo "[standby] taking base backup..."
    until pg_basebackup -h "$UPSTREAM_HOST" -p 5432 -D "$PGDATA" -U "${REPLICATION_USER:-replicator}" -Fp -Xs -P -R; do
      echo "[standby] basebackup failed, retrying in 3 seconds"; sleep 3
    done
    chmod 0700 "$PGDATA"
    printf '%s:5432:*:%s:%s\n' "$UPSTREAM_HOST" "${REPLICATION_USER:-replicator}" "$REPLICATION_PASSWORD" > "$PGDATA/.pgpass"
    chmod 0600 "$PGDATA/.pgpass"
  fi
fi

exec /usr/local/bin/docker-entrypoint.sh "$@"
