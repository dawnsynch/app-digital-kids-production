#!/usr/bin/env bash
set -Eeuo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/common.sh"
load_runtime_environment

require_command docker
require_command curl
require_command python3
docker compose version >/dev/null
assert_expected_target

for key in DEPLOY_ENV COMPOSE_PROJECT_NAME RELEASE_REF API_IMAGE WEB_IMAGE PROXY_IMAGE POSTGRES_IMAGE PUBLIC_HOSTNAME \
  PUBLIC_BASE_URL TLS_CERT_PATH TLS_KEY_PATH APP_ENV DATABASE_URL POSTGRES_USER POSTGRES_PASSWORD \
  POSTGRES_DB JWT_SECRET_KEY FRONTEND_BASE_URL ALLOWED_ORIGINS GUARDIAN_CONSENT_ENFORCEMENT \
  ADMIN_ACCESS_ENABLED ADMIN_MFA_ENFORCED LIVE_AI_PROCESSING_ENABLED \
  MAX_AI_REQUESTS_PER_LEARNER_PER_DAY MAX_AI_REQUESTS_PER_HOUSEHOLD_PER_DAY \
  MAX_DAILY_PROVIDER_SPEND_USD; do
  require_value "$key"
done

[[ "$DEPLOY_ENV" == "staging" || "$DEPLOY_ENV" == "production" ]] || fail "DEPLOY_ENV must be staging or production"
[[ "$APP_ENV" == "$DEPLOY_ENV" ]] || fail "APP_ENV must match DEPLOY_ENV"
[[ "$COMPOSE_PROJECT_NAME" == *"$DEPLOY_ENV"* ]] || fail "Compose project name must identify its environment"
[[ "$DATABASE_URL" == postgresql* ]] || fail "Deployment requires PostgreSQL"
[[ "$DATABASE_URL" == *"@postgres:"* ]] || fail "Self-hosted Compose DATABASE_URL must target the private postgres service"
[[ "$GUARDIAN_CONSENT_ENFORCEMENT" == "true" ]] || fail "Guardian consent enforcement must remain enabled"
[[ "$ADMIN_ACCESS_ENABLED" == "false" ]] || fail "Administrative access remains disabled until approved MFA/IdP exists"
[[ "$FRONTEND_BASE_URL" == https://* ]] || fail "Frontend URL must use HTTPS"
[[ "$PUBLIC_BASE_URL" == https://* ]] || fail "Public base URL must use HTTPS"
[[ "$ALLOWED_ORIGINS" != "*" ]] || fail "Credentialed CORS cannot use a wildcard origin"
[[ -f "$TLS_CERT_PATH" && -f "$TLS_KEY_PATH" ]] || fail "TLS certificate/key files are missing"
[[ "$JWT_SECRET_KEY" != replace-* && ${#JWT_SECRET_KEY} -ge 32 ]] || fail "JWT secret is still a placeholder or too short"
[[ "$POSTGRES_PASSWORD" != replace-* && ${#POSTGRES_PASSWORD} -ge 16 ]] || fail "Database password is still a placeholder or too short"
assert_immutable_image "$API_IMAGE"
assert_immutable_image "$WEB_IMAGE"
assert_immutable_image "$PROXY_IMAGE"
assert_immutable_image "$POSTGRES_IMAGE"
[[ "$RELEASE_REF" =~ ^[0-9a-f]{40}$ ]] || fail "RELEASE_REF must be a full 40-character Git SHA"

if [[ "$LIVE_AI_PROCESSING_ENABLED" == "true" ]]; then
  [[ "${MOCK_AI_MODE:-false}" == "false" ]] || fail "Live AI and mock AI cannot both be enabled"
  require_value OPENAI_API_KEY
  [[ "$OPENAI_API_KEY" != replace-* ]] || fail "OpenAI key is still a placeholder"
  [[ "$MAX_DAILY_PROVIDER_SPEND_USD" != "0" ]] || fail "Live AI requires an approved non-zero spend ceiling"
fi

available_mb="$(df -Pm "$REPOSITORY_ROOT" | awk 'NR==2 {print $4}')"
minimum_mb="${MIN_FREE_DISK_MB:-3072}"
(( available_mb >= minimum_mb )) || fail "Insufficient disk: ${available_mb}MB free; ${minimum_mb}MB required"

compose config --quiet
log "Preflight passed for $DEPLOY_ENV on the approved target; no services were changed"
