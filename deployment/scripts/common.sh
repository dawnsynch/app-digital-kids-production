#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
REPOSITORY_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd -P)"
RUNTIME_ENV_FILE="${RUNTIME_ENV_FILE:-}"

log() { printf '[digital-kids] %s\n' "$*"; }
fail() { printf '[digital-kids] ERROR: %s\n' "$*" >&2; exit 1; }
require_command() { command -v "$1" >/dev/null 2>&1 || fail "Required command not found: $1"; }
require_value() { [[ -n "${!1:-}" ]] || fail "Required value is missing: $1"; }

load_runtime_environment() {
  [[ -n "$RUNTIME_ENV_FILE" ]] || fail "Set RUNTIME_ENV_FILE to the approved server-side environment file"
  [[ -f "$RUNTIME_ENV_FILE" ]] || fail "Runtime environment file does not exist: $RUNTIME_ENV_FILE"
  local mode
  mode="$(stat -c '%a' "$RUNTIME_ENV_FILE" 2>/dev/null || stat -f '%Lp' "$RUNTIME_ENV_FILE")"
  [[ "$mode" == "600" || "$mode" == "400" ]] || fail "Runtime environment file must have mode 0600 or 0400 (found $mode)"

  local preserved_names=(API_IMAGE WEB_IMAGE PROXY_IMAGE POSTGRES_IMAGE RELEASE_REF DEPLOY_ENV EXPECTED_HOSTNAME)
  local name
  for name in "${preserved_names[@]}"; do
    if [[ -n "${!name:-}" ]]; then
      printf -v "_DK_PRESERVED_${name}" '%s' "${!name}"
    fi
  done

  set -a
  # The restricted file is operator-controlled and must use shell-compatible KEY=value syntax.
  # shellcheck disable=SC1090
  source "$RUNTIME_ENV_FILE"
  set +a

  for name in "${preserved_names[@]}"; do
    local preserved_var="_DK_PRESERVED_${name}"
    if [[ -n "${!preserved_var:-}" ]]; then
      printf -v "$name" '%s' "${!preserved_var}"
      export "$name"
    fi
  done
}

compose() {
  local files=(-f "$REPOSITORY_ROOT/docker-compose.prod.yml")
  if [[ "${DEPLOY_ENV:-}" == "staging" ]]; then
    files+=(-f "$REPOSITORY_ROOT/docker-compose.staging.yml")
  fi
  docker compose --env-file "$RUNTIME_ENV_FILE" "${files[@]}" "$@"
}

assert_immutable_image() {
  local value="$1"
  [[ "$value" != *:latest ]] || fail "latest is not an approved release identifier"
  if [[ "$value" != *@sha256:* && ! "$value" =~ :sha-[0-9a-f]{7,64}$ ]]; then
    fail "Image must use a sha-* tag or sha256 digest: ${value%%:*}"
  fi
}

assert_expected_target() {
  require_value EXPECTED_HOSTNAME
  local actual short
  actual="$(hostname -f 2>/dev/null || hostname)"
  short="$(hostname)"
  [[ "$EXPECTED_HOSTNAME" == "$actual" || "$EXPECTED_HOSTNAME" == "$short" ]] \
    || fail "Target mismatch: this host is '$actual', not the approved target"
}

state_dir() {
  printf '%s\n' "${DEPLOY_STATE_DIR:-/var/lib/digital-kids/state/${DEPLOY_ENV}}"
}

acquire_deploy_lock() {
  DEPLOY_LOCK_DIR="${DEPLOY_LOCK_DIR:-$(state_dir)/deploy.lock}"
  mkdir -p "$(dirname -- "$DEPLOY_LOCK_DIR")"
  if ! mkdir "$DEPLOY_LOCK_DIR" 2>/dev/null; then
    fail "Another deployment appears active: $DEPLOY_LOCK_DIR"
  fi
  trap 'rmdir "$DEPLOY_LOCK_DIR" 2>/dev/null || true' EXIT INT TERM
}

write_release_manifest() {
  local outcome="$1" previous_api="${2:-}" previous_web="${3:-}"
  local directory manifest temporary
  directory="$(state_dir)"
  mkdir -p "$directory"
  umask 077
  manifest="$directory/release.json"
  temporary="${manifest}.tmp.$$"
  python3 - "$temporary" "$outcome" "${RELEASE_REF}" "${API_IMAGE}" "${WEB_IMAGE}" \
    "${PROXY_IMAGE}" "${POSTGRES_IMAGE}" "$previous_api" "$previous_web" <<'PY'
import json, pathlib, sys
from datetime import datetime, timezone
path = pathlib.Path(sys.argv[1])
path.write_text(json.dumps({
    "recorded_at": datetime.now(timezone.utc).isoformat(),
    "outcome": sys.argv[2], "release_ref": sys.argv[3],
    "api_image": sys.argv[4], "web_image": sys.argv[5],
    "proxy_image": sys.argv[6], "postgres_image": sys.argv[7],
    "previous_api_image": sys.argv[8] or None,
    "previous_web_image": sys.argv[9] or None,
}, indent=2) + "\n")
PY
  mv "$temporary" "$manifest"
}
