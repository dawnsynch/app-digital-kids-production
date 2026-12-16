# Phase 3D-2 System Admin Lite — Implementation and Acceptance

Date: 3 December 2026
Repository: `/Users/denisgikundi/Desktop/aipoc/digital-kids-learning-platform-ui-backend`
Decision: **CONDITIONAL GO for controlled commit; NO GO for production admin access until MFA is enforced**

## 1. Starting Git baseline and commit

- Branch: `main`.
- Starting commit: `8587ac06a7aef14ef8a8053961b9a43e973badc1` (`feat(security): implement phase 3d-1 privacy hardening`).
- Phase 3D-1 was committed before this milestone.
- Existing unrelated Bible Learning, assessment UI, Phase 4, stabilization, discovery, and pilot-readiness work was already dirty and was preserved.
- No commit or push was performed.

## 2. Implementation summary

Phase 3D-2 adds a default-deny, authenticated operations portal within the existing FastAPI/React application. It includes an explicit admin role, controlled CLI provisioning, tracked/revocable sessions, real operational metrics, paginated minimum-necessary account directories, conflict-safe account status management, typed runtime controls, AI usage/cost metadata, safe audit views, and non-secret health indicators.

The implementation reuses the existing JWT, session, audit, consent, OpenAI, FastAPI, SQLAlchemy, React Router, and CSS architecture. No new service, policy engine, payment system, or database was introduced.

## 3. Admin authentication and provisioning

- Existing role value `admin` is exposed internally as `SYSTEM_ADMIN_ROLE` and is never inferred from email/domain.
- `scripts/create_admin.py` requires `--confirm-create`, reads the password with `getpass`, enforces a minimum 12-character letter-and-number password, records `admin_provisioned`, and never logs the password.
- Existing parents/learners cannot be silently promoted. Existing admins also cause a fail-safe error.
- Public parent registration always creates `parent`; no public admin-creation endpoint exists.
- Admin login uses the existing tracked `ParentSession` infrastructure, rate limiting, credential version, expiry, revocation, and secure logout.
- `ADMIN_ACCESS_ENABLED=false` is the default deployment control.
- Production configuration validation refuses enabled admin access unless `ADMIN_MFA_ENFORCED=true`.
- The application does not claim to implement MFA. Production privileged access remains blocked until a proven IdP/MFA integration is configured.

Bootstrap example (after applying migration `20261203_08`):

```bash
python scripts/create_admin.py \
  --full-name "Authorized Operator" \
  --email "operator@example.org" \
  --confirm-create
```

## 4. Authorization and role design

- Every `/admin/*` endpoint uses `require_system_admin` server-side.
- The dependency checks both the persisted role and deployment admin-access switch.
- Parent, learner, missing, expired, revoked, inactive, and role-forged identities are rejected by the existing token/session validation chain.
- Admin tokens do not satisfy `require_parent` or `require_learner`; no impersonation feature was added.
- Permission areas are documented in `SYSTEM_ADMIN_PERMISSIONS` for future role separation without introducing a policy engine.

## 5. Dashboard metrics

`GET /admin/dashboard` provides persisted counts for parent/learner account status, AI operations, successful/failed operations, estimated cost, missing-cost completeness, recent security events, and effective live-AI availability. Time filters are `today`, `7d`, and `30d`; boundaries are calculated in UTC. Missing cost remains `null`, never zero.

## 6. Parent management

- Cursor-paginated search by approved name/email fields.
- Minimum-necessary directory and detail responses.
- Learner/consent summary and recent safe event types.
- Suspension/reactivation requires confirmation, an 8–240 character reason, admin authorization, and expected status version.
- Suspension atomically deactivates the parent, increments credential version, revokes account and associated learner sessions, revokes unused handoffs, and applies a reversible `parent_admin` restriction to eligible learners.
- Reactivation restores only learner restrictions created by that parent suspension. Independently restricted learners remain restricted.
- Historical assignments, attempts, submissions, and interactions are not deleted or rewritten.

## 7. Learner management

- Cursor-paginated search with safe parent/grade/status/consent fields.
- Minimal learner restriction/reactivation uses status versions and invalidates learner sessions.
- Parent ownership remains unchanged.
- Reactivation is rejected while the associated parent remains inactive.
- Admin access never grants or bypasses guardian consent.

## 8. Global settings

`SystemSetting` is a typed singleton, not a generic key/value store. It covers runtime AI availability, model subset, learner/household quotas, question and marking limits, daily estimated-spend limit, operation-specific switches, and versioned pricing metadata.

- Effective controls are the intersection/minimum of deployment restrictions and runtime settings.
- Runtime settings cannot enable live AI when the deployment switch is off.
- Runtime model values must be a non-empty subset of the deployment allowlist.
- Sensitive changes and quota increases require explicit confirmation and a reason.
- Optimistic concurrency uses `expected_version`; stale changes return HTTP 409.
- Active requests query the database, so there is no process-local settings cache. Multi-instance consistency depends on all instances sharing the same production database.

## 9. AI usage and cost monitoring

`AIUsageEvent` records one logical provider operation for academic questions/lessons, learner practice, parent assignment generation, Bible lessons, and AI marking. Idempotent replays return stored work without inserting another usage event.

Safe fields include operation/request references, minimum-necessary household/learner references, model, prompt version, provider status, provider attempts, duration, provider-reported tokens when available, and versioned Decimal cost estimates. Raw prompts, learner answers, answer keys, API keys, and provider credentials are excluded.

The API provides totals, per-operation and per-model breakdowns, top household references, and paginated events. Incomplete token/cost data is labelled incomplete; estimates are not represented as provider invoices or commercial billing.

## 10. Security audit interface

- Reuses append-only `SecurityAuditEvent` records.
- Adds safe actor/target references and target type.
- Provides cursor pagination plus event, outcome, and UTC date filters.
- Descriptions are synthesized from event type and an allowlisted reason field. Raw metadata is never serialized.
- Administrative provisioning, access, status changes, and settings changes are audited.
- Database-level tamper-evident/immutable storage remains a deployment concern; no false forensic immutability claim is made.

## 11. System health

`GET /admin/system/health` reports API/database availability, current and expected schema revision, effective AI switch state, recent AI failure count, MFA requirement, and warnings. It exposes no URLs, secrets, credentials, or connection strings and makes no billable provider call.

## 12. React routes and screens

- Public entry: `/admin/sign-in`.
- Protected portal: `/admin`.
- Screens: overview, parents, learners, AI usage, system settings, security audit, and system health.
- Admin state uses the existing in-memory access-token model and is cleared on logout/authentication failure.
- Parent/learner identities are redirected away from protected admin routes.
- Desktop uses a sticky operations sidebar; mobile uses a horizontally scrollable navigation and dedicated secure-logout control.
- Tables, loading/error/empty states, confirmations, success feedback, and responsive controls are included without a new UI library.

## 13. Backend endpoints

- `GET /admin/dashboard`
- `GET /admin/parents`
- `GET /admin/parents/{id}`
- `POST /admin/parents/{id}/suspend`
- `POST /admin/parents/{id}/reactivate`
- `GET /admin/learners`
- `GET /admin/learners/{id}`
- `POST /admin/learners/{id}/suspend`
- `POST /admin/learners/{id}/reactivate`
- `GET /admin/settings`
- `PATCH /admin/settings`
- `GET /admin/ai-usage`
- `GET /admin/audit`
- `GET /admin/system/health`

Compatibility aliases `/admin/summary` and `/admin/students` retain authorization.

## 14. Database migration

- New Alembic head: `20261203_08`, based on `20261202_07`.
- Additive user suspension/version columns and audit actor/target columns.
- New typed `system_settings` and append-only `ai_usage_events` tables with operational indexes.
- SQLite upgrade → downgrade to `20261202_07` → re-upgrade passed on a disposable database.
- No migration was run against the active development database.

## 15. Security controls

- Deployment-default admin deny and production MFA validation.
- Server-side role authorization and tracked-session validation.
- Mandatory reasons/confirmations and OCC for privileged changes.
- Session/handoff invalidation on suspension.
- Existing consent checks remain in all generation/marking routes.
- Provider calls use effective database/deployment controls and the effective model allowlist.
- Learner, household, question, marking, operation, and daily estimated-spend controls fail safely.
- `store=False`, prompt minimization, mock mode, and existing parent/learner authentication remain intact.

## 16. Functional regression results

- Backend: **111 passed**, 0 failed, 3 framework deprecation warnings.
- New backend admin coverage: authorization, real metrics, pagination/search, safe status transitions, session invalidation, historical preservation, concurrency, settings validation/OCC, unavailable usage/cost, safe audit rendering, and provisioning refusal.
- React: **72 passed** across 22 files.
- New React coverage: dashboard data/unavailable cost, suspension confirmation, directory refresh, and settings conflict feedback.

## 17. Desktop and mobile screenshots

- Desktop: [phase3d2-admin-chromium.png](phase3d2-admin-chromium.png)
- Mobile: [phase3d2-admin-mobile-chrome.png](phase3d2-admin-mobile-chrome.png)

Screenshots use the isolated Playwright database and synthetic accounts.

## 18. Test and verification results

| Gate | Result |
|---|---|
| Pytest | 111 passed |
| Vitest | 72 passed in 22 files |
| TypeScript | Passed |
| Vite production build | Passed |
| Admin Playwright desktop/mobile | 4 passed |
| Complete isolated Playwright suite | 165 passed, 3 existing viewport-specific skips |
| Migration upgrade/downgrade/re-upgrade | Passed on disposable SQLite |
| `git diff --check` | Passed |
| Ruff | Repository-wide scan reports pre-existing lint debt; focused Phase 3D-2 scan has no security-critical finding after reviewed exceptions |
| Docker builds | API and web images passed |
| JavaScript dependency audit | 0 known production vulnerabilities |
| Python dependency audit | No known vulnerabilities in both requirements files |
| Credential scan | No private-key/provider-key signature found; example placeholders only |

Playwright uses ports 5174/8010, creates a unique temporary SQLite database, provisions only a test-mode synthetic admin, uses mock AI, and refuses to seed outside `APP_ENV=test`. Browser plugin tooling was not available, so the repository's Playwright harness was used.

## 19. Database preservation evidence

The active database was never migrated, restored, reset, or used by automated tests. The test database paths were temporary and separate.

Initial non-invasive evidence captured before implementation: 34 users, 16 students, 38 assessment attempts, 22 learning interactions, revision `20261120_06`, integrity `ok`, zero foreign-key violations.

During final verification, a copied WAL-aware snapshot reported 34 users, 16 students, 39 assessment attempts, and 23 learning interactions. The active WAL/SHM hashes also changed while work was in progress. The automated test configuration cannot address the active path, so this is consistent with concurrent use by an already-running development application, but exact unchanged-state certification is not possible. This drift is an acceptance condition to reconcile before a controlled commit; no attempt was made to reverse it.

Final observed hashes were database `9cee83867414f04858fa89166671a2af8663f4050eba792b4bcff63348848dbb`, WAL `e9505749a9b0f768ac6d889db7a6c06bf85d239b217ce1f6cfdcd6532c675151`, and SHM `ee5052c55fa8d40d328596191846436d344e6854847327f6a66ad02f82301650`. Counts, revision, integrity, foreign-key result, and hashes were stable across the final test/security/build gates.

## 20. Known limitations

- No MFA/IdP integration is implemented; production admin access remains blocked.
- SQLite provides development-grade concurrency only; production multi-instance operation still depends on the planned shared database/deployment milestone.
- Historical AI requests without reliable provider usage remain unavailable and are not backfilled with invented values.
- Estimated provider cost is not an invoice and requires approved pricing configuration.
- Admin password recovery intentionally remains unsupported rather than reusing parent email recovery without a privileged identity policy.
- Centralized alerting, tamper-evident audit retention, and infrastructure observability remain deployment responsibilities.

## 21. Outstanding pilot blockers

1. Configure and verify a proven MFA/identity-provider control, then enable `ADMIN_ACCESS_ENABLED` only with `ADMIN_MFA_ENFORCED` in production.
2. Reconcile/attribute the active-database WAL activity and capture a quiet final preservation baseline.
3. Define production audit retention/access, approved AI pricing, spending budget, and operator runbook ownership.

## 22. Controlled Git commit scope

Eligible Phase 3D-2 files after final gates:

- `.env.example` (Phase 3D-2 hunks only)
- `backend/app/admin_schemas.py`
- `backend/app/config.py`
- `backend/app/models.py`
- `backend/app/routes/admin.py`
- `backend/app/routes/assessment_workflow.py` (Phase 3D-2 hunks only)
- `backend/app/routes/assignments.py`
- `backend/app/routes/auth.py`
- `backend/app/routes/bible_learning.py` (Phase 3D-2 hunks only)
- `backend/app/routes/revision.py`
- `backend/app/security.py`
- `backend/app/services/admin_controls.py`
- `backend/app/services/openai_service.py`
- `backend/app/services/practice_generation.py`
- `backend/app/services/security_controls.py`
- `frontend/playwright.config.ts`
- `frontend/src/App.tsx` (Phase 3D-2 hunks only)
- `frontend/src/api/client.ts` (Phase 3D-2 hunks only)
- `frontend/src/api/types.ts` (Phase 3D-2 hunks only)
- `frontend/src/auth/AuthContext.tsx`
- `frontend/src/auth/AuthRoutes.tsx`
- `frontend/src/components/admin/AdminLayout.tsx`
- `frontend/src/pages/AdminPages.tsx`
- `frontend/src/pages/AdminPages.test.tsx`
- `frontend/src/pages/AdminSignInPage.tsx`
- `frontend/src/styles/admin.css`
- `frontend/src/styles/index.css`
- `frontend/tests/admin-lite.spec.ts`
- `migrations/versions/20261203_08_phase3d2_system_admin_lite.py`
- `scripts/create_admin.py`
- `scripts/seed_test_admin.py`
- `tests/conftest.py`
- `tests/test_admin_lite.py`
- this report and its two screenshots.

Mixed files must be staged by reviewed hunk. All unrelated Bible Learning, assessment presentation, Phase 4, stabilization, discovery, pilot-readiness, test artifact, runtime database, WAL/SHM, local environment, and build-output changes must remain unstaged.

## 23. Acceptance decision

**CONDITIONAL GO for a controlled Phase 3D-2 commit.** Core Admin Lite authorization, account safety, operational controls, safe usage visibility, audit, health, UI, migration, and regressions are implemented and verified. There is no identified admin authorization bypass, uncontrolled privilege, child-content exposure, unsafe suspension behavior, or broken AI kill switch.

**NO GO for production administrative access** until MFA is enforced and the remaining operational gates in section 21 are closed. The controlled commit recommendation remains conditional on reconciliation of concurrent active-database drift.
