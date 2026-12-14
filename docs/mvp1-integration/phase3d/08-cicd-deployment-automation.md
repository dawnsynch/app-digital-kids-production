# Phase 3D-6 CI/CD Deployment Automation

Status: implemented for GitHub Actions; repository hosting, environments and remote credentials must be configured by an authorized owner.

## 1. Pipeline model

Four workflows are deliberately separated:

1. `ci.yml` runs backend tests on disposable SQLite and PostgreSQL, clean migration/schema comparison, React unit tests, TypeScript, build, full Playwright against isolated PostgreSQL, correctness linting, dependency audits, secret scanning, script syntax and Compose validation.
2. `container-publish.yml` runs only after successful main-branch CI (or an authorized manual dispatch), builds and scans each image, publishes only `sha-<full-commit>` tags to GHCR, and stores image digests as artifacts. It never publishes `latest`.
3. `deploy-staging.yml` is manual, targets the protected `staging` GitHub environment, validates a full SHA, uses pinned SSH host keys, and invokes the server-side deployment script.
4. `deploy-production.yml` is manual, serialized, requires a change reference and the protected `production` environment. Configure required reviewers; without that GitHub environment rule, this workflow must remain disabled and an equivalent manual approval record is required.

Pull-request code cannot access deployment credentials. CI does not package runtime secrets. Deployment uses registry-pull over restricted SSH; no privileged self-hosted runner is placed on the VPS.

## 2. Required GitHub configuration

Create protected environments `staging` and `production`. Scope these secrets separately:

- `DEPLOY_SSH_PRIVATE_KEY`: dedicated deploy identity, no passphrase only if environment controls and key restrictions are approved;
- `DEPLOY_SSH_KNOWN_HOSTS`: verified host-key line acquired through a trusted channel, not blind `ssh-keyscan` in the job;
- `DEPLOY_SSH_TARGET`: approved `user@host`;
- `DEPLOY_PATH`: fixed repository checkout path;
- `RUNTIME_ENV_FILE`: fixed mode-0600 server path.

Production needs required reviewers, protected branches/tags, restricted secret access and one deployment at a time. Confirm the GitHub plan enforces these controls. Use GHCR package permissions so Actions can write and the VPS can read only required packages.

## 3. Release workflow

### First staging deployment

1. Merge an accepted commit to the protected main branch.
2. Confirm all `CI quality gates` jobs passed.
3. Confirm the image workflow succeeded and download/check the digest artifacts.
4. Prepare the private staging server and synthetic runtime environment.
5. Dispatch `Deploy private staging` with the exact 40-character SHA.
6. Review GitHub logs and `/srv/digital-kids/state/staging/release.json`.
7. Execute the manual synthetic smoke journey in the VPS guide.

### Future production release

1. Accept the same immutable SHA in private staging.
2. Record application, security/privacy, database/backup and change approvals.
3. Confirm a recent encrypted backup has passed disposable restore verification.
4. Confirm migration compatibility and rollback boundary.
5. Dispatch `Deploy production with approval` using the accepted SHA and change reference.
6. A required reviewer approves the production environment.
7. The remote script rechecks host identity, secrets, consent/admin/AI gates, disk, Compose, backup freshness, one Alembic head and health.
8. Observe metrics/logs for the approved window before closing the change.

Production is not deployed on every push to main.

## 4. Failure behavior

- A failed required CI job makes the aggregate `ci-required` job fail and prevents automatic publication.
- A vulnerability scan failure prevents publication of the SHA tag.
- Bad release SHA, host-key mismatch, wrong hostname, missing secret, placeholder, `latest` tag, unsafe admin/consent configuration, low disk, stale backup, multiple Alembic heads or failed health checks stop deployment.
- A deployment lock prevents overlapping deploy/rollback operations.
- The release manifest is written only after health succeeds.
- The script never invokes `down -v`, prunes volumes or recreates PostgreSQL storage.

If a workflow fails, inspect the failed step and server status. Do not rerun blindly after a migration failure.

## 5. Rollback automation

Application-image rollback is allowed only after migration compatibility review:

```bash
RUNTIME_ENV_FILE=<runtime-env> \
PREVIOUS_RELEASE_REF=<full-sha> \
PREVIOUS_API_IMAGE=<immutable-api-ref> \
PREVIOUS_WEB_IMAGE=<immutable-web-ref> \
ROLLBACK_SCHEMA_COMPATIBLE=true \
./deployment/scripts/rollback.sh
```

This never reverses Alembic or restores a database. If the schema is not backward compatible or PostgreSQL has accepted writes requiring data recovery, stop and use the Phase 3D-4 recovery runbook. Update the restricted runtime release values after a successful rollback.

## 6. Secret rotation

1. Schedule a maintenance window appropriate to the credential.
2. Create the replacement in the approved secret system/server file without logging it.
3. For database credentials, coordinate PostgreSQL role alteration and URL update atomically; retain a tested break-glass route.
4. For JWT signing, understand that replacement revokes existing sessions unless a multi-key strategy is deliberately implemented.
5. For OpenAI, rotate provider-side first, update the restricted file and revoke the old key after verification.
6. Redeploy the same immutable image pair, run health/synthetic login, then record the rotation.
7. If exposure is suspected, revoke first and follow incident response.

Never place credentials in workflow inputs, image tags, commit messages or artifacts.

## 7. Supply-chain limitations

Actions are version-pinned by major/release tags rather than immutable action SHAs and Python requirements currently use bounded version ranges rather than a fully hashed lock. Container images are release-tagged immutably and SBOM/provenance is enabled, but action-SHA pinning and a reviewed Python lock with hashes remain hardening work before production infrastructure approval.
