#!/usr/bin/env bash
set -Eeuo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/common.sh"
load_runtime_environment
require_command curl

attempts="${HEALTHCHECK_ATTEMPTS:-30}"
delay="${HEALTHCHECK_DELAY_SECONDS:-4}"
curl_tls_args=()
if [[ -n "${HEALTHCHECK_CA_CERT:-}" ]]; then
  [[ -f "$HEALTHCHECK_CA_CERT" ]] || fail "HEALTHCHECK_CA_CERT does not exist"
  curl_tls_args+=(--cacert "$HEALTHCHECK_CA_CERT")
fi
for ((attempt=1; attempt<=attempts; attempt++)); do
  api_json="$(curl --silent --show-error --fail --max-time 10 "${curl_tls_args[@]}" "${PUBLIC_BASE_URL%/}/api/health" 2>/dev/null || true)"
  release="$(curl --silent --show-error --fail --max-time 10 "${curl_tls_args[@]}" "${PUBLIC_BASE_URL%/}/release.txt" 2>/dev/null || true)"
  if [[ "$api_json" == *'"status":"healthy"'* || "$api_json" == *'"status": "healthy"'* ]]; then
    if [[ "${release//$'\n'/}" == "$RELEASE_REF" ]]; then
      compose exec -T postgres pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null
      current="$(compose run --rm --no-deps api alembic current 2>/dev/null)"
      [[ -n "$current" ]] || fail "Alembic revision could not be determined"
      log "Frontend, API, PostgreSQL and release identity are healthy"
      exit 0
    fi
  fi
  sleep "$delay"
done
fail "Health verification failed after $attempts attempts"
