require "uri"
require "swd"

# Keycloak работает по HTTP внутри учебного Docker-стенда.
SWD.url_builder = URI::HTTP
