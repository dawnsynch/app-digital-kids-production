#!/usr/bin/env bash
set -Eeuo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/common.sh"
load_runtime_environment
assert_expected_target

printf 'Environment: %s\n' "$DEPLOY_ENV"
printf 'Expected release: %s\n' "$RELEASE_REF"
compose ps

if compose ps --status running postgres | grep -q postgres; then
  printf 'Database readiness: '
  compose exec -T postgres pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" || true
  printf 'Alembic revision: '
  compose run --rm --no-deps api alembic current 2>/dev/null || true
else
  printf 'Database readiness: not running\n'
fi

manifest="$(state_dir)/release.json"
if [[ -f "$manifest" ]]; then
  python3 - "$manifest" <<'PY'
import json, sys
p = json.load(open(sys.argv[1]))
print(f"Last deployment: {p.get('outcome')} at {p.get('recorded_at')}")
print(f"Recorded release: {p.get('release_ref')}")
PY
else
  printf 'Last deployment: no release manifest\n'
fi

latest_backup="${BACKUP_DIR:-}/latest.manifest.json"
if [[ -n "${BACKUP_DIR:-}" && -f "$latest_backup" ]]; then
  python3 - "$latest_backup" <<'PY'
import json, sys
p = json.load(open(sys.argv[1]))
print(f"Last verified backup: {p.get('verified_at', 'not verified')} ({p.get('file')})")
PY
else
  printf 'Last verified backup: unavailable\n'
fi
