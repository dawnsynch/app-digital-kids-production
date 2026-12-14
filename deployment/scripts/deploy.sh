#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "$SCRIPT_DIR/common.sh"
load_runtime_environment
acquire_deploy_lock

"$SCRIPT_DIR/preflight.sh"

prior_backend_image=""
prior_frontend_image=""
manifest="$(state_dir)/release.json"
if [[ -f "$manifest" ]]; then
  prior_backend_image="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("api_image") or "")' "$manifest")"
  prior_frontend_image="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("web_image") or "")' "$manifest")"
fi

if [[ "${DEPLOY_SKIP_PULL:-false}" == "true" ]]; then
  [[ "$DEPLOY_ENV" == "staging" ]] || fail "DEPLOY_SKIP_PULL is permitted only for isolated staging rehearsal"
  log "Using preloaded images for isolated staging rehearsal"
else
  log "Pulling the approved immutable images"
  compose pull postgres api frontend reverse-proxy
fi
compose up -d postgres

for _ in {1..30}; do
  compose exec -T postgres pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null 2>&1 && break
  sleep 2
done
compose exec -T postgres pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null \
  || fail "PostgreSQL did not become ready"

heads="$(compose run --rm --no-deps api alembic heads 2>/dev/null)"
[[ "$(printf '%s\n' "$heads" | sed '/^[[:space:]]*$/d' | wc -l | tr -d ' ')" == "1" ]] \
  || fail "Expected exactly one Alembic head"
current="$(compose run --rm --no-deps api alembic current 2>/dev/null || true)"
if [[ -n "$current" && "${REQUIRE_FRESH_BACKUP:-false}" == "true" ]]; then
  backup_manifest="${BACKUP_DIR:?Set BACKUP_DIR}/latest.manifest.json"
  [[ -f "$backup_manifest" ]] || fail "A verified fresh backup is required before migrating an existing production database"
  python3 - "$backup_manifest" "${MAX_BACKUP_AGE_HOURS:-24}" <<'PY'
import json, sys
from datetime import datetime, timezone
payload = json.load(open(sys.argv[1]))
created = datetime.fromisoformat(payload["created_at"])
age = (datetime.now(timezone.utc) - created).total_seconds() / 3600
if payload.get("verified") is not True or age > float(sys.argv[2]):
    raise SystemExit("backup manifest is unverified or stale")
PY
fi

log "Applying the single approved Alembic migration step"
compose --profile operations run --rm migrate
compose up -d --remove-orphans api frontend reverse-proxy
"$SCRIPT_DIR/healthcheck.sh"
write_release_manifest success "$prior_backend_image" "$prior_frontend_image"
log "Deployment completed: $RELEASE_REF"
