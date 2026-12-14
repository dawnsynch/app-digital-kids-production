#!/usr/bin/env bash
set -Eeuo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/common.sh"
load_runtime_environment
assert_expected_target
require_command age
require_command sha256sum
require_value BACKUP_DIR
require_value BACKUP_AGE_RECIPIENT

umask 077
mkdir -p "$BACKUP_DIR"
lock_dir="$BACKUP_DIR/backup.lock"
mkdir "$lock_dir" 2>/dev/null || fail "A backup is already running"
temporary_dump="$(mktemp "${TMPDIR:-/tmp}/digital-kids-backup.XXXXXX")"
trap 'rm -f "$temporary_dump"; rmdir "$lock_dir" 2>/dev/null || true' EXIT INT TERM

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_file="$BACKUP_DIR/postgres-${DEPLOY_ENV}-${timestamp}.dump.age"
manifest_file="${backup_file}.manifest.json"

compose exec -T postgres pg_dump \
  --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --format=custom --no-owner --no-acl >"$temporary_dump"
[[ -s "$temporary_dump" ]] || fail "pg_dump produced an empty file"
age --recipient "$BACKUP_AGE_RECIPIENT" --output "$backup_file" "$temporary_dump"

digest="$(sha256sum "$backup_file" | awk '{print $1}')"
revision="$(compose run --rm --no-deps api alembic current 2>/dev/null | tail -n 1)"
python3 - "$manifest_file" "$timestamp" "$backup_file" "$digest" "$revision" <<'PY'
import json, pathlib, sys
from datetime import datetime, timezone
path = pathlib.Path(sys.argv[1])
path.write_text(json.dumps({
    "created_at": datetime.now(timezone.utc).isoformat(),
    "backup_timestamp": sys.argv[2],
    "file": pathlib.Path(sys.argv[3]).name,
    "sha256": sys.argv[4],
    "alembic_revision_output": sys.argv[5],
    "encrypted": True,
    "verified": False,
}, indent=2) + "\n")
PY
log "Encrypted backup created; run restore-verify.sh before it is eligible for deployment evidence"
log "Backup: $backup_file"
