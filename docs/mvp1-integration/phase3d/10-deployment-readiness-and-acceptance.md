# Phase 3D-6 Deployment Readiness and Acceptance

Date: 12 December 2026

Status: **GO for deployment tooling; CONDITIONAL GO for a private synthetic staging deployment; NO GO for production infrastructure acceptance, production cutover or external family onboarding.** No remote server, DNS, firewall, production database or public service was accessed or changed.

## 1. Git and data baseline

- Branch: `main`.
- Starting HEAD: `d3e43e0b12b165f28f53d94db9f35bc9be0985a2` (`feat(database): complete phase 3d-4 postgresql migration support`).
- Phase 3D-4 is committed.
- The working tree already contained extensive unrelated learner-login, learner-experience, Bible, assessment, Phase 4, UI/UX, discovery and screenshot changes. They were preserved and excluded from Phase 3D-6 implementation.
- The active SQLite database, WAL and SHM were not opened by deployment validation and are checked by hash before/after testing.

## 2. Readiness gap matrix

| Area | Before Phase 3D-6 | Implemented repository baseline | External/remaining dependency |
|---|---|---|---|
| Compose | SQLite, API/web host ports | TLS proxy, private API/PostgreSQL, isolated volume/network, health/log limits | VPS inventory and staging rehearsal |
| API image | Alembic in every startup | non-root worker image; migration removed from startup | hashed Python dependency lock |
| Frontend | production build with basic Nginx | unprivileged Nginx, SPA fallback, cache/security rules, release identity | browser validation through real TLS |
| Proxy/TLS | hard-coded legacy hosts and HTTP | generic same-origin TLS proxy, redirect, limits, headers | authorized certificate, DNS, origin firewall |
| PostgreSQL | Phase 3D-4 test Compose | private service, durable env-specific volume, explicit migration | production roles/TLS or managed DB decision |
| Secrets | broad `.env.example` | separate sanitized staging/production server templates and validation | approved secret manager/rotation ownership |
| Deployment | manual legacy scripts | target/release checks, lock, health, status, rollback boundary | remote deploy identity and approvals |
| Backup | legacy SQLite scripts | encrypted PostgreSQL dump and disposable restore verification | age key custody, off-server storage, schedule/alerts |
| CI | combined test/build/latest publish | required CI, scan, SHA publication, manual protected deploys | GitHub environment configuration/action SHA pinning |
| Monitoring | container health only | health/status/log baseline and operating runbook | host/uptime alert destination and owners |
| Governance | controls implemented but incomplete | consent/admin/AI gates enforced by preflight | MFA/IdP, guardian verification, retention and provider approvals |

## 3. Implemented architecture

- Nginx is the only public container and serves HTTP redirect plus TLS.
- React assets run in an unprivileged read-only container; `/api` is same-origin.
- FastAPI runs UID/GID 10001 with read-only root, dropped capabilities and configurable workers.
- PostgreSQL 18.7 has no host port and uses a project-specific named volume.
- Backend can reach outbound providers through the application network; PostgreSQL is isolated on an internal database network.
- Alembic runs once through the `migrate` profile before workers update.
- All services have health checks and bounded JSON logs.
- Image references must be SHA tags/digests; `latest` is rejected.

## 4. Security decisions

- Production preflight rejects disabled guardian consent, wildcard CORS, HTTP public URLs, placeholder/short secrets and enabled administrator access.
- Admin remains disabled even if `ADMIN_MFA_ENFORCED=true`; this phase does not claim MFA exists.
- Live AI requires an explicit key, allowlist configuration and non-zero approved spend ceiling; templates default to mock mode/live off.
- API/PostgreSQL ports are not published.
- Proxy trusts forwarded headers only inside the unexposed private Compose network.
- Secrets are loaded from a mode-0600 server file and never copied into images/frontend.
- TLS requires a mounted certificate/key; Cloudflare must use Full (strict).

Known hardening gaps: default application logs are not fully structured; GitHub actions use release tags rather than immutable action SHAs; Python production dependencies do not yet have a reviewed hash-locked file; no production admin MFA/IdP or secure recovery email provider exists.

## 5. Database and recovery controls

Deployment never performs SQLite migration. For an existing PostgreSQL database, production deployment requires a verified backup manifest within the configured age. Backup is custom-format, encrypted with age and checksummed. Restore verification uses a unique disposable PostgreSQL container/network/volume, validates Alembic, foreign-key state and safe counts, and deletes only its generated resources.

Application rollback is image-only and requires explicit schema-compatibility acknowledgement. Post-write database recovery follows `06-postgresql-cutover-and-recovery-runbook.md`.

Proposed RPO/RTO are 24 hours/4 hours pending approval and measured rehearsal. PITR is not implemented.

## 6. Validation evidence

All validation used `/tmp`, dedicated local ports, synthetic secrets and disposable Docker resources. No test used the active development API or active SQLite data.

| Check | Result |
|---|---|
| Shell syntax and whitespace | Passed; all deployment scripts parse and `git diff --check` is clean |
| Production/staging Compose rendering | Passed |
| Synthetic preflight | Passed |
| Wrong target refusal | Passed |
| Production/staging admin-enable refusal | Passed |
| Concurrent deployment lock refusal | Passed |
| API image build | Passed; runtime UID/GID 10001, no Alembic startup command |
| Web image build | Passed; runtime UID/GID 101, production Vite build |
| Four-image vulnerability gate | Passed; final API, web, proxy and flattened PostgreSQL images each report 0 fixable High/Critical findings in Trivy |
| Disposable PostgreSQL base-to-head | Passed; current dirty-tree head `20261212_10` |
| One-time migration/idempotent rerun | Passed |
| PostgreSQL volume persistence across restart | Passed |
| Local TLS reverse proxy | Passed; HTTP routing, API routing, release identity and required headers verified |
| Encrypted backup | Passed with age encryption and SHA-256 manifest |
| Disposable restore verification | Passed after correcting the table check from `assessments` to `assessment_attempts`; revision, constraints and safe counts verified |
| Backend on isolated SQLite | 125 passed; two FastAPI lifespan deprecation warnings |
| Backend on disposable PostgreSQL | 125 passed; inherited deprecation/table-cycle warnings |
| React unit tests | 82 passed across 27 files |
| TypeScript | Passed |
| Production frontend build | Passed; 210 modules transformed |
| Playwright on disposable PostgreSQL | 153 passed, 3 established mobile skips; API 8010, frontend 5174 |
| Ruff correctness profile | Passed |
| Python dependency audits | No known vulnerabilities in either requirements file |
| npm audit | 0 vulnerabilities |
| Gitleaks on exact Phase 3D-6 artifacts | Passed after renaming one false-positive shell variable; no leaks found |
| Workflow YAML parsing | Four workflows parsed successfully |
| Disposable resource cleanup | No Phase 3D-6 containers or volumes remain |

Initial scans correctly blocked the upstream web, proxy and PostgreSQL layers. Package upgrades cleared the API/web/proxy findings. The PostgreSQL build additionally replaces the vulnerable Go-based `gosu` helper with compatible `su-exec` and flattens the final filesystem so the removed binary is absent from published layers; the resulting image both initialized successfully and passed the zero High/Critical gate.

The local runtime rehearsal used the current dirty tree, which also contains an unrelated uncommitted learner-login migration `20261212_10`. Phase 3D-6 does not stage or depend on that migration. The accepted migration baseline remains `20261204_09`; CI will test the exact committed snapshot when a controlled commit is later authorized.

Active SQLite initial and final hashes were identical:

- database: `0e5122090cee2375987cd9ae51aef2e7a88d240b475987edc744128aa61111bd`;
- WAL: `ded844df8333cebc3e639c913635b9e071c50849872bc9b5dfbd394424917b6b`;
- SHM: `7ffb1c0e5a28ac325ca0e157914a007762d1c5519714db87e97ca50de9582fbb`.

## 7. Server prerequisites still unknown

- provider, distribution/version, CPU/RAM/storage/bandwidth and public/private addressing;
- other hosted workloads, reverse proxy, Docker configuration and firewall behavior;
- approved hostnames, Cloudflare zone settings and certificate approach;
- GitHub repository/environment plan and required-reviewer support;
- deployment identity, registry read credentials and trusted host key;
- managed versus self-hosted PostgreSQL decision and role/TLS design;
- monitoring/alert endpoints, off-server backup destination and named owners;
- expected concurrency, data growth and maintenance window.

These must be verified, not invented.

## 8. Acceptance decisions

1. **Deployment tooling: GO.** Local builds, Compose, safety gates, PostgreSQL, TLS routing, migration control, backup/restore, health, persistence and regressions passed.
2. **Private staging deployment: CONDITIONAL GO.** It may proceed only after VPS inventory, restricted SSH/GitHub environment setup, private DNS/TLS, synthetic data and named operators are approved. No remote deployment has occurred.
3. **Production infrastructure readiness: NO GO.** The real host, capacity, firewall/Docker behavior, origin restriction, DNS/TLS, secret store, database roles/TLS, off-server backup schedule, monitoring/alerts and owners are unverified. Action SHA pinning and a reviewed hash-locked Python dependency set also remain hardening items.
4. **Actual production cutover: NO GO.** It is neither authorized nor rehearsed against a frozen current-data snapshot. Phase 3D-4 cutover approvals and one-authoritative-database controls remain mandatory.
5. **External family pilot onboarding: NO GO.** Admin MFA/IdP, approved guardian verification, secure recovery-email delivery, retention/deletion operations, provider data governance, incident response and cost approvals remain incomplete.

## 9. Proposed controlled commit scope

Only these 33 Phase 3D-6 paths are eligible. `D` means the obsolete deployment entry point is intentionally removed:

- `D .github/workflows/deploy.yml`
- `.github/workflows/ci.yml`
- `.github/workflows/container-publish.yml`
- `.github/workflows/deploy-staging.yml`
- `.github/workflows/deploy-production.yml`
- `Dockerfile.api`
- `Dockerfile.proxy`
- `Dockerfile.postgres`
- `docker-compose.prod.yml`
- `docker-compose.staging.yml`
- `D docker-compose.server-build.yml`
- `frontend/Dockerfile`
- `frontend/nginx.conf`
- `deployment/env/production.env.example`
- `deployment/env/staging.env.example`
- `deployment/nginx/reverse-proxy.conf`
- `D deployment/nginx/kids.dawnsynch.co.ke.conf`
- `D deployment/nginx/kids-api.dawnsynch.co.ke.conf`
- `deployment/scripts/common.sh`
- `deployment/scripts/preflight.sh`
- `deployment/scripts/deploy.sh`
- `deployment/scripts/healthcheck.sh`
- `deployment/scripts/rollback.sh`
- `deployment/scripts/backup.sh`
- `deployment/scripts/restore-verify.sh`
- `deployment/scripts/status.sh`
- `D deployment/scripts/backup-database.sh`
- `D deployment/scripts/restore-database.sh`
- `D deployment/scripts/validate-deployment.sh`
- `docs/mvp1-integration/phase3d/07-remote-vps-deployment-guide.md`
- `docs/mvp1-integration/phase3d/08-cicd-deployment-automation.md`
- `docs/mvp1-integration/phase3d/09-production-operations-runbook.md`
- `docs/mvp1-integration/phase3d/10-deployment-readiness-and-acceptance.md`

Existing `.env.example`, application code, active database/WAL/SHM, learner-login migration, learner experience, Bible, assessment, Phase 4, UI/UX, discovery, pilot and screenshot changes are explicitly excluded. No file is staged, no commit was created and no push/deployment occurred.
