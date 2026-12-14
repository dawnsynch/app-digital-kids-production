#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "$SCRIPT_DIR/common.sh"
load_runtime_environment
acquire_deploy_lock
assert_expected_target

[[ "${ROLLBACK_SCHEMA_COMPATIBLE:-false}" == "true" ]] \
  || fail "Set ROLLBACK_SCHEMA_COMPATIBLE=true only after reviewing migration compatibility"
require_value PREVIOUS_RELEASE_REF
require_value PREVIOUS_API_IMAGE
require_value PREVIOUS_WEB_IMAGE
[[ "$PREVIOUS_RELEASE_REF" =~ ^[0-9a-f]{40}$ ]] || fail "Previous release must be a full Git SHA"
assert_immutable_image "$PREVIOUS_API_IMAGE"
assert_immutable_image "$PREVIOUS_WEB_IMAGE"

current_api="$API_IMAGE"
current_web="$WEB_IMAGE"
export RELEASE_REF="$PREVIOUS_RELEASE_REF"
export API_IMAGE="$PREVIOUS_API_IMAGE"
export WEB_IMAGE="$PREVIOUS_WEB_IMAGE"

log "Rolling application images back without changing the database or persistent volume"
compose pull api frontend
compose up -d --no-deps api frontend
compose up -d --no-deps reverse-proxy
"$SCRIPT_DIR/healthcheck.sh"
write_release_manifest rollback "$current_api" "$current_web"
log "Image rollback completed. Update the restricted runtime release values before the next operation."
