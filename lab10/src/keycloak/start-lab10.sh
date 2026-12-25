#!/bin/bash
set -euo pipefail
TEMPLATE=/opt/keycloak/data/import/realm-volunteer.template.json
REALM=/opt/keycloak/data/import/volunteer-realm.json
sed \
  -e "s|\${KEYCLOAK_GITLAB_CLIENT_SECRET}|${KEYCLOAK_GITLAB_CLIENT_SECRET}|g" \
  -e "s|\${KEYCLOAK_GRAFANA_CLIENT_SECRET}|${KEYCLOAK_GRAFANA_CLIENT_SECRET}|g" \
  -e "s|\${KEYCLOAK_TEST_USER}|${KEYCLOAK_TEST_USER}|g" \
  -e "s|\${KEYCLOAK_TEST_PASSWORD}|${KEYCLOAK_TEST_PASSWORD}|g" \
  "$TEMPLATE" > "$REALM"
exec /opt/keycloak/bin/kc.sh start-dev --import-realm
