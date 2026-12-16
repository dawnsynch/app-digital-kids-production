#!/usr/bin/env bash
set -Eeuo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/common.sh"
load_runtime_environment
require_command age
require_command docker
require_command sha256sum
require_value BACKUP_AGE_IDENTITY_FILE
[[ -f "$BACKUP_AGE_IDENTITY_FILE" ]] || fail "Age identity file does not exist"

[[ $# -eq 1 ]] || fail "Usage: restore-verify.sh <encrypted-backup.dump.age>"
backup_file="$1"
[[ -f "$backup_file" ]] || fail "Backup does not exist: $backup_file"
manifest_file="${backup_file}.manifest.json"
[[ -f "$manifest_file" ]] || fail "Backup manifest does not exist: $manifest_file"

expected_digest="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$manifest_file")"
actual_digest="$(sha256sum "$backup_file" | awk '{print $1}')"
[[ "$expected_digest" == "$actual_digest" ]] || fail "Encrypted backup checksum mismatch"

identifier="digital-kids-restore-${DEPLOY_ENV}-$$"
container_name="${identifier}-postgres"
volume_name="${identifier}-data"
network_name="${identifier}-network"
temporary_dump="$(mktemp "${TMPDIR:-/tmp}/digital-kids-restore.XXXXXX")"
restore_password="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
cleanup() {
  docker rm -f "$container_name" >/dev/null 2>&1 || true
  docker volume rm "$volume_name" >/dev/null 2>&1 || true
  docker network rm "$network_name" >/dev/null 2>&1 || true
  rm -f "$temporary_dump"
}
trap cleanup EXIT INT TERM

age --decrypt --identity "$BACKUP_AGE_IDENTITY_FILE" --output "$temporary_dump" "$backup_file"
docker network create "$network_name" >/dev/null
docker volume create "$volume_name" >/dev/null
docker run --detach --name "$container_name" --network "$network_name" \
  --env POSTGRES_PASSWORD="$restore_password" --env POSTGRES_DB=digital_kids_restore_verify \
  --volume "$volume_name:/var/lib/postgresql" "${POSTGRES_IMAGE:-postgres:18.7-alpine}" >/dev/null

for _ in {1..45}; do
  docker exec "$container_name" pg_isready -U postgres -d digital_kids_restore_verify >/dev/null 2>&1 && break
  sleep 2
done
docker exec "$container_name" pg_isready -U postgres -d digital_kids_restore_verify >/dev/null \
  || fail "Disposable restore database did not become ready"
docker exec -i "$container_name" pg_restore --username postgres --dbname digital_kids_restore_verify \
  --exit-on-error --no-owner --no-acl <"$temporary_dump"

revision="$(docker exec "$container_name" psql -U postgres -d digital_kids_restore_verify -Atc 'SELECT version_num FROM alembic_version')"
[[ -n "$revision" ]] || fail "Restored database has no Alembic revision"
invalid_constraints="$(docker exec "$container_name" psql -U postgres -d digital_kids_restore_verify -Atc \
  "SELECT count(*) FROM pg_constraint WHERE contype = 'f' AND NOT convalidated")"
[[ "$invalid_constraints" == "0" ]] || fail "Restored database contains unvalidated foreign keys"
safe_counts="$(docker exec "$container_name" psql -U postgres -d digital_kids_restore_verify -Atc \
  "SELECT 'users=' || count(*) FROM users UNION ALL SELECT 'students=' || count(*) FROM students UNION ALL SELECT 'assessment_attempts=' || count(*) FROM assessment_attempts UNION ALL SELECT 'learning_interactions=' || count(*) FROM learning_interactions")"

python3 - "$manifest_file" "$revision" "$safe_counts" <<'PY'
import json, pathlib, sys
from datetime import datetime, timezone
path = pathlib.Path(sys.argv[1])
payload = json.loads(path.read_text())
payload.update({
    "verified": True,
    "verified_at": datetime.now(timezone.utc).isoformat(),
    "restored_revision": sys.argv[2],
    "safe_counts": sys.argv[3].splitlines(),
})
path.write_text(json.dumps(payload, indent=2) + "\n")
latest = path.parent / "latest.manifest.json"
latest.write_text(json.dumps(payload, indent=2) + "\n")
PY
log "Encrypted backup restored and verified in a disposable PostgreSQL instance"
log "Revision: $revision"
printf '%s\n' "$safe_counts"
