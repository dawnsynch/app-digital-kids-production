# Phase 3D-3 Parent Controls and AI Metering — Implementation and Acceptance

Date: 2026-12-04 (Africa/Nairobi)

## 1. Git baseline

- Repository: `/Users/denisgikundi/Desktop/aipoc/digital-kids-learning-platform-ui-backend`
- Branch: `main`
- Baseline HEAD: `dfe3b50745b00824ecd8143084d995c6c04d0ffd`
- Baseline commit: `feat(admin): implement phase 3d-2 system admin lite`
- Previous migration head: `20261203_08`
- Phase 3D-3 migration: `20261204_09`
- No commit or push was performed.

The worktree already contained unrelated and mixed Phase 4/Bible Learning, assessment-presentation, retry, discovery and pilot-readiness changes. Those changes were preserved. Phase 3D-3 therefore requires selective hunk staging in the mixed files identified below.

## 2. Existing capability reuse and gap closure

| Capability | Reused | Phase 3D-3 addition |
| --- | --- | --- |
| Deployment and admin AI controls | `SystemSetting`, `effective_controls`, operation feature gates and admin audit | Parent/learner limits are always narrowed by effective admin/deployment ceilings; cached-input pricing is added |
| Authentication and ownership | Parent JWT, learner PIN session, suspension enforcement and owned-student helpers | Parent-scoped settings/usage APIs and learner-safe allowance API |
| Consent | Existing academic, Bible and AI-purpose checks at operation routes | Reservation is invoked only after mandatory authentication/consent checks |
| Provider layer | Existing OpenAI/fallback generation services | Provider usage normalization and provider response metadata propagation; no duplicate provider client |
| Idempotency | Existing logical request IDs and assignment/marking state machines | Unique logical-operation reservation key and separate provider-attempt records |
| Usage records | `AIUsageEvent` and existing admin usage views | Atomic reservation lifecycle, cached-token accounting, unknown-cost preservation and parent reporting |
| Cost controls | Admin global daily spend and centralized pricing | Household cost ceiling, maximum exposure reservation and final reconciliation |
| Parent portal | Existing protected parent routes and dashboard | AI Controls and AI Usage screens with loading, error, confirmation, stale-write, reset and cancel behavior |

## 3. Parent controls implementation

The parent API exposes:

- `GET /parent/ai/settings`
- `PATCH /parent/ai/settings/household`
- `PATCH /parent/ai/settings/learners/{student_id}`
- `POST /parent/ai/settings/learners/{student_id}/reset`
- `GET /parent/ai/usage?period=today|7d|30d&cursor=...&limit=...`

The learner-safe API exposes:

- `GET /learner/ai/allowance`

Parent updates require an expected version and a bounded audit reason. SQL conditional updates prevent silent stale-browser overwrites. Ownership failures are concealed as `404`. Parent limits cannot exceed or disable stricter admin ceilings. Reset restores current server-side defaults rather than historical values.

The React controls expose household generation/cost settings and learner lesson, Practice, question-count, self-directed generation and Bible generation settings. Effective values, daily remaining values and the Nairobi reset time are visible. Restrictive changes require confirmation. Save success is displayed only after the API confirms it. Explicit cancel and reset actions are available.

## 4. Effective household policy hierarchy

The typed resolver applies the most restrictive value in this order:

1. Deployment restrictions.
2. System Admin Lite effective settings and operation gates.
3. Existing authentication, suspension and guardian-consent checks.
4. Household daily generation and cost ceilings.
5. Learner daily lesson/Practice/question and feature settings.
6. Existing operation-specific quotas, including marking and question-count controls.

Daily windows are calculated by the server using `Africa/Nairobi`, then stored/compared in UTC. Browser time is not authoritative.

## 5. AI operation registry

| Stable operation | Entry point | Existing authorization/consent | Provider path | Logical request/retry behavior |
| --- | --- | --- | --- | --- |
| `academic_question_generation` | `POST /revision/generate` | Parent ownership and academic consent | Existing validated question generator | Existing request ID; unique reservation |
| `academic_lesson_generation` | `POST /revision/learner/lessons` | Learner PIN, owned profile and academic consent | Existing learning-package generator | Existing request ID; persisted lesson replay is zero-cost |
| `practice_question_generation` | `POST /revision/learner/generate` | Learner PIN, owned profile and academic consent | Existing validated Practice generator | Existing request ID; persisted assessment retrieval is zero-cost |
| `parent_assignment_generation` | Assignment publish endpoint | Parent ownership, consent and assignment lifecycle | Existing assignment question generator | Existing publish request ID and assignment reservation retained |
| `assessment_marking` / `ai_marking` | `POST /revision/parent/assessments/{id}/mark` | Parent ownership, consent and marking lifecycle | Existing marking provider | Existing marking request ID; persistence failure safely recovers |
| `bible_lesson_generation` | `POST /bible-learning/learner/lessons` | Learner PIN, Bible consent and catalog validation | Existing Bible generation service | Existing request ID; saved Bible lessons remain readable |
| `coding_lesson_generation` | `POST /learning/coding` | Existing authenticated route and learner consent | Existing provider service | Legacy route now enters governance layer |
| `spiritual_lesson_generation` | `POST /learning/spiritual` | Existing authenticated/deprecated route and consent | Existing provider service | Legacy route now enters governance layer |
| `hobby_activity_generation` | `POST /hobbies/activity` | Existing ownership and academic consent | Existing provider service | Legacy route now enters governance layer |

No new provider gateway was introduced.

## 6. Reservation and quota architecture

`AIUsageReservation` separates logical allowance consumption from `AIProviderAttempt` billing attempts.

Lifecycle states are `reserved`, `in_progress`, `completed`, `reconciled`, `failed`, `denied`, `expired` and `uncertain`. The implementation:

1. Resolves identity, consent and effective policy before provider use.
2. Opens a short database transaction.
3. Recovers expired reservations.
4. Checks learner, household and global request/cost capacity.
5. Reserves one logical unit and a conservative per-operation USD exposure.
6. Commits before the provider call.
7. Records the provider result and reconciles actual estimated cost.
8. Releases the request unit on known failure.
9. Retains conservative cost exposure for an unknown provider outcome.

For SQLite, `BEGIN IMMEDIATE` serializes the short check-and-reserve critical section. The provider is never called while a SQLite write transaction remains open. A thread-based boundary test proves that two learners cannot both reserve the last shared household unit. Application-process locks are not used or claimed as multi-instance protection.

For PostgreSQL, the model and unique constraints remain portable, but the reservation transaction should be changed to row locking or an equivalent database isolation strategy during the future PostgreSQL migration.

Generation allowances exclude parent-triggered marking, which remains governed by its marking quota. The parent remaining-allowance display uses the same generation-only taxonomy as enforcement.

## 7. Provider usage and cost accounting

Provider metadata now normalizes:

- Input tokens.
- Output tokens.
- Cached input tokens.
- Model.
- Provider response/request reference when available.
- Provider status.
- Duration.
- Generation attempt/retry count.
- Logical request reference.
- Pricing version and USD estimate.

Metering records contain operational identifiers and counts, not raw child answers, prompts, reflections or credentials.

## 8. Pricing and estimation methodology

Pricing remains centralized in System Admin Lite. The configuration now supports input, cached-input and output USD prices per million tokens. Calculation uses `Decimal`/SQL numeric values:

`uncached input × input price + cached input × cached price + output × output price`

If cached pricing is absent, cached tokens use the normal input price. If required pricing or provider usage is absent, usage remains recorded and cost is `null`/Unavailable; it is never silently represented as zero. The pricing version is attached to usage and provider-attempt records. Estimates are explicitly not invoices, settled charges, credits or wallet balances.

## 9. Admin integration

The existing admin controls remain authoritative. Phase 3D-3 adds cached-input pricing, learner consumption and quota-denial aggregates to the existing admin contracts without changing the admin permission model. Production administrative access remains disabled by deployment policy unless the accepted MFA/IdP gate is satisfied.

## 10. Parent usage dashboard

`/parent/ai-usage` provides today, seven-day and thirty-day views with:

- Requests in period and today.
- Today’s allowance denials.
- Usage by learner.
- Usage by operation.
- Estimated provider cost when complete.
- Cursor-paginated recent operations.
- Explicit Unavailable copy when pricing/usage is incomplete.

Every query is constrained by the authenticated parent ID. Learners receive allowance counts only and never household financial details.

## 11. Database migration

Migration `20261204_09` is additive and creates:

- `household_ai_settings`
- `learner_ai_settings`
- `ai_usage_reservations`
- `ai_provider_attempts`
- `system_settings.cached_input_cost_per_million`

It adds ownership, lifecycle, expiry, time-window and logical-idempotency indexes. No payment, wallet, invoice, ledger or subscription tables are introduced.

The migration was tested only against `/private/tmp/phase3d3-migration.czejrF/migration.db`:

- Upgrade from empty database through `20261204_09`: pass.
- Downgrade to `20261203_08`: pass.
- Re-upgrade to `20261204_09`: pass.
- Final Alembic head: `20261204_09`.
- `PRAGMA integrity_check`: `ok`.
- `PRAGMA foreign_key_check`: no rows/violations.

The active development database was not opened by SQLite tooling and was not migrated.

## 12. Security, privacy and failure behavior

- Existing parent/learner role, PIN, suspension, ownership and consent dependencies remain in front of provider execution.
- Global feature gates and model/provider controls remain authoritative.
- Cross-household settings and usage access is denied.
- Structured denial codes distinguish parent restrictions, global restrictions, learner limits, household limits, question limits and cost ceilings.
- A critical reservation failure fails closed before provider execution.
- Unknown provider outcomes remain `uncertain` with conservative exposure instead of being recorded as free.
- Marking database-persistence failure rolls back the route transaction before governance recovery, preventing SQLite lock leakage.
- Saved lessons, history, feedback and progress retrieval do not reserve quota or call the provider.

## 13. Automated verification

| Gate | Result |
| --- | --- |
| Backend Pytest | **118 passed**, 0 failed, 3 framework deprecation warnings |
| React/Vitest | **77 passed** across 24 files, 0 failed |
| TypeScript | Pass |
| Vite production build | Pass; 222 modules transformed |
| Full isolated Playwright | **169 passed, 3 pre-existing explicit mobile skips, 0 failed** out of 172 |
| Focused Phase 3D-3 Playwright | **4 passed**, 0 failed across desktop and Pixel 5 |
| Migration cycle | Pass: upgrade/downgrade/re-upgrade |
| Disposable DB integrity/FKs | `ok`; 0 FK violations |
| Docker API build | Pass; `digital-kids-api:phase3d3` |
| Docker frontend build | Pass; `digital-kids-web:phase3d3` |
| Focused new-file Ruff | Pass with established repository policy exceptions (`B008`, `UP017`, `FURB157`, `E501`) |
| Repository-wide Ruff statistics | **403 existing/baseline findings**; non-zero gate |
| npm production audit | 0 vulnerabilities |
| Python dependency audit | 0 known vulnerabilities |
| Git whitespace | Pass |
| Added-line credential pattern scan | No credential found; only documented `.env.example` placeholder `OPENAI_API_KEY=sample-key` was matched |

The three Playwright skips are the existing mobile-only exclusions for the desktop-oriented restored Bible visual test and two desktop-sidebar interaction tests. No Phase 3D-3 test is skipped.

## 14. Visual acceptance evidence

Inspected evidence:

- `phase3d3-parent-ai-controls-1600x900.png`
- `phase3d3-parent-ai-controls-1440x900.png`
- `phase3d3-parent-ai-controls-chromium.png` (1280-class desktop)
- `phase3d3-parent-ai-controls-1024x768.png`
- `phase3d3-parent-ai-controls-mobile-chrome.png` (Pixel 5)
- `phase3d3-parent-ai-usage-chromium.png`
- `phase3d3-parent-ai-usage-mobile-chrome.png`

The controls are readable, labels remain associated with inputs, effective/remaining values are distinct, success feedback is visible, save/cancel/reset actions are clear, and no overlap or horizontal scrolling was observed. The Pixel 5 layout intentionally stacks cards and actions into a long single-column page.

## 15. Active database preservation evidence

The same non-invasive SHA-256 values were recorded before and after all automated testing:

- `data/digital_kids_assistant.db`: `9cee83867414f04858fa89166671a2af8663f4050eba792b4bcff63348848dbb`
- `data/digital_kids_assistant.db-wal`: `e9505749a9b0f768ac6d889db7a6c06bf85d239b217ce1f6cfdcd6532c675151`
- `data/digital_kids_assistant.db-shm`: `ee5052c55fa8d40d328596191846436d344e6854847327f6a66ad02f82301650`

Playwright used ports `8010`/`5174`, a generated `/tmp/digital-kids-playwright-*` SQLite database, mock AI and synthetic accounts. It set `reuseExistingServer: false`. No active API or database was reused.

## 16. Known limitations and pilot-readiness blockers

1. Cost remains an estimate based on configured pricing; invoice reconciliation is not implemented.
2. Pricing must be maintained operationally. Unknown prices intentionally produce Unavailable cost.
3. SQLite reservation serialization is correct for the current deployment but must be redesigned with explicit PostgreSQL row-lock/isolation behavior during migration.
4. Legacy coding/spiritual/hobby calls did not previously expose stable client request IDs; governance generates a server reference and records each invocation separately.
5. Unexpected process termination after provider invocation may remain `uncertain` until stale recovery/operations review; this is deliberate fail-safe accounting.
6. Commercial credits, KES conversion, wallets, M-Pesa, subscriptions, invoices and payment reconciliation are excluded.
7. Repository-wide Ruff remains red with 403 baseline findings despite focused Phase 3D-3 lint passing.
8. External pilot readiness still requires production MFA/approved IdP, production pricing ownership, operational alerts/runbooks and a real-provider non-child-data smoke gate.

## 17. Future commercial-credit integration points

Without implementing financial functionality, the architecture provides stable seams for a future separately accepted phase:

- Logical operation ID and provider-attempt separation.
- Reserved versus reconciled estimated provider cost.
- Versioned USD pricing provenance.
- Household and learner ownership references.
- Explicit unknown/uncertain outcomes.
- Append-only usage history suitable for later reconciliation exports.

Any future credits system must remain separate from provider metering and introduce its own immutable financial ledger, settlement, refund and dispute semantics.

## 18. Controlled commit scope

### Full-file Phase 3D-3 paths

- `backend/app/ai_governance_schemas.py`
- `backend/app/routes/parent_ai.py`
- `backend/app/services/ai_governance.py`
- `migrations/versions/20261204_09_phase3d3_parent_ai_governance.py`
- `frontend/src/pages/ParentAIControlsPage.tsx`
- `frontend/src/pages/ParentAIControlsPage.test.tsx`
- `frontend/src/pages/ParentAIUsagePage.tsx`
- `frontend/src/pages/ParentAIUsagePage.test.tsx`
- `frontend/src/styles/parent-ai.css`
- `frontend/tests/parent-ai-governance.spec.ts`
- `tests/test_parent_ai_governance.py`
- The seven `docs/mvp1-integration/phase3d/phase3d3-*.png` visual artifacts listed above.
- This report.

### Modified paths that are Phase 3D-3-only or can normally be staged in full after final diff review

- `backend/app/admin_schemas.py`
- `backend/app/config.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/routes/admin.py`
- `backend/app/routes/assignments.py`
- `backend/app/routes/hobbies.py`
- `backend/app/routes/learning.py`
- `backend/app/services/admin_controls.py`
- `backend/app/services/practice_generation.py`
- `frontend/src/pages/AdminPages.test.tsx`
- `frontend/src/pages/ParentDashboardPage.tsx`
- `frontend/src/styles/index.css`

### Mixed paths requiring selective hunk staging

- `.env.example`: stage only cached-input pricing configuration; exclude unrelated sample key, mock-mode and quota changes unless separately approved.
- `backend/app/routes/assessment_workflow.py`: stage Phase 3D-3 reservation/finalization/failure-recovery hunks and the rollback-before-recovery correction; preserve unrelated pagination/marking changes for their owning milestone.
- `backend/app/routes/bible_learning.py`: stage governance reservation and metering hunks only; preserve unrelated Phase 4C work.
- `backend/app/routes/revision.py`: stage governance integration hunks only; preserve unrelated learning-package changes.
- `backend/app/services/openai_service.py`: stage normalized provider usage/provider-response metadata hunks only; preserve unrelated Bible/educational changes.
- `frontend/src/App.tsx`: stage only parent AI imports/routes; preserve unrelated Bible routes.
- `frontend/src/api/client.ts`: stage structured denial-message handling and parent AI methods; preserve unrelated Bible and assessment pagination hunks.
- `frontend/src/api/types.ts`: stage cached pricing, admin learner/denial usage, and parent AI contracts; preserve unrelated Bible and assessment types.
- `tests/test_assessment_workflow.py`: stage the governance-aware persistence failure regression hunk only; preserve unrelated marking tests.

Do not stage active database/WAL/SHM files, `frontend/dist`, Playwright test results, temporary databases, unrelated discovery/pilot documents, Phase 4 files or existing Bible UI changes.

## 19. Final recommendation

**CONDITIONAL GO for a controlled Phase 3D-3 commit.**

No critical security, cross-household disclosure, accounting, concurrency or uncontrolled-provider-call defect remains in the verified scope. All application, migration, Docker, dependency and isolated browser tests pass, and active SQLite files are byte-for-byte unchanged. The condition is repository hygiene: the repository-wide Ruff gate remains red with 403 baseline findings and mixed-file selective staging is mandatory. This condition does not block an isolated controlled commit but must be recorded and owned before external pilot acceptance.

Commercial use, external pilot launch, PostgreSQL migration and payments remain separate NO-GO gates until their own acceptance criteria are met.
