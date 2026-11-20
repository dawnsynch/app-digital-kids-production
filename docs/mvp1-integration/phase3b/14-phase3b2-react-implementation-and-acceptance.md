# Phase 3B-2 React Implementation and Acceptance

Date: 17 November 2026
Branch: `main`
Baseline: `3f81635a15212496c000053fbb6e5d993679222b` (`feat(assignments): complete phase 3b-1 backend and stabilization`)

## Phase 3B-1 baseline confirmation

The accepted Phase 3B-1 work is committed at the baseline above. The commit contains the intended assignment model/schema, parent assignment routes and services, shared CBC/generation services, assessment-workflow integration, regression tests, Playwright isolation changes, acceptance documentation, and Alembic revision `migrations/versions/20261113_05_phase3b_assignment_foundation.py`. No database recovery, restore, reset, or migration was repeated during Phase 3B-2.

## Recommendation

**Phase 3B-2: GO.** The parent assignment-management React integration is complete on the accepted Phase 3B-1 API. Automated tests, production builds, security boundaries, lifecycle behavior, responsive rendering, and active-data preservation checks passed. No backend or migration changes were required.

**Phase 3C: CONDITIONAL GO for a separately approved, controlled backend-first milestone; not a release GO.** Learner assignment list/detail/start contracts remain intentionally absent and must be implemented and security-tested before learner assignment UI can be accepted. Phase 3C was not started.

## Implementation summary

- Added a protected parent assignment directory with server-side learner, status, subject, due-date, and cursor-pagination controls.
- Added shared create/edit form behavior using real learner and curriculum option data.
- Added parent assignment detail, lifecycle status, generated assessment status, and assessment-review navigation.
- Added publish and cancel confirmation flows with stable request identifiers, safe retry behavior, optimistic concurrency versions, and `409` reload handling.
- Enforced server lifecycle editability in the UI: drafts are fully editable, published assignments expose only server-allowed fields, started assignments allow only instructions and due-date extensions, and submitted/completed/cancelled assignments are read-only.
- Prevented a started-assignment instructions edit from resending an unchanged due date, which the backend correctly treats as a non-extension conflict.
- Made exact assignment timestamps explicitly name the display timezone and added Escape/focus restoration behavior to confirmation dialogs.
- Kept learner assignment routes out of scope for Phase 3B-2.
- Added focused unit and end-to-end coverage for authorization, ownership concealment, pagination, stale responses, retry semantics, concurrency, lifecycle restrictions, and responsive layouts.

## Route inventory

| Route | Access | Purpose |
| --- | --- | --- |
| `/parent/assignments` | Authenticated parent | Assignment directory, filters, pagination, and empty/error states |
| `/parent/assignments/new` | Authenticated parent | Create a draft assignment |
| `/parent/assignments/:assignmentId` | Owning parent | Assignment and linked-assessment detail with allowed lifecycle actions |
| `/parent/assignments/:assignmentId/edit` | Owning parent | Lifecycle-aware assignment editing |

The parent dashboard now links to Assignments. No unsupported aggregate assignment counts were added.

## Components and modules

- `ParentAssignmentsPage`: filtered cursor directory with stale-response protection.
- `ParentAssignmentFormPage`: create/edit form, validation, dependency resets, field locks, retry and conflict recovery.
- `ParentAssignmentDetailPage`: lifecycle actions, assessment state, review navigation, confirmation dialogs.
- `AssignmentDialog`: accessible confirmation surface.
- `AssignmentStatusBadge`: assignment-state presentation independent of assessment state.
- `assignments/assignment.ts`: lifecycle field derivation, timezone formatting, request-ID creation, and safe error mapping.
- Assignment API DTOs and thin client methods in `frontend/src/api`.

## API mapping

| UI operation | API |
| --- | --- |
| Load curriculum options | `GET /api/parent/assignments/options` → backend `GET /parent/assignments/options` |
| List assignments | `GET /api/parent/assignments` → backend `GET /parent/assignments` |
| Read assignment | `GET /api/parent/assignments/{assignment_id}` → backend `GET /parent/assignments/{assignment_id}` |
| Create draft | `POST /api/parent/assignments` → backend `POST /parent/assignments` |
| Update assignment | `PATCH /api/parent/assignments/{assignment_id}` → backend `PATCH /parent/assignments/{assignment_id}` |
| Publish/generate assessment | `POST /api/parent/assignments/{assignment_id}/publish` → backend `POST /parent/assignments/{assignment_id}/publish` |
| Cancel assignment | `POST /api/parent/assignments/{assignment_id}/cancel` → backend `POST /parent/assignments/{assignment_id}/cancel` |
| Review submitted assessment | Existing parent assessment review route |

The frontend sends the accepted `due_local` plus `due_timezone` contract, not a client-invented UTC field. Mutation payloads preserve `version` and the relevant request ID exactly.

## Validation and lifecycle behavior

- Required learner, subject, strand, difficulty, term, title, and question-count inputs are validated before submission.
- Grade is derived from the selected learner. Subject changes clear an incompatible strand selection.
- Title and instruction length limits mirror the accepted API contract.
- Draft creation retains one request ID across an uncertain network retry.
- Publish and cancel retain their request IDs while the outcome is uncertain.
- A new publish request ID is offered only after a known generation failure where the server confirms retry is safe.
- `409` stale-version responses provide a `Reload latest` recovery action.
- Publish and cancel require explicit confirmation; cancellation supports an optional reason.
- Assignment status and generated assessment status are displayed separately.
- Published, started, submitted, and cancelled edit/action restrictions follow `allowed_actions` and lifecycle state from the server.

## Authorization and security review

- All four routes are protected by the existing parent route guard.
- Learner sessions cannot open parent assignment management.
- Cross-parent assignment reads remain concealed by the API and are covered by end-to-end tests.
- No changes were made to learner or parent authentication.
- No secrets, tokens, runtime database files, WAL/SHM files, Playwright artifacts, or local environment files are part of the Phase 3B-2 change set.
- `npm audit --audit-level=high` passed. Two existing moderate React Router advisories remain below the requested threshold.

## UI and responsive QA

- Verified desktop, tablet, and mobile widths at 1440, 1280, 768, and 390 pixels.
- Verified no horizontal overflow in the assignment directory flow.
- Verified loading, error, retry, empty, filtered, paginated, success, confirmation, conflict, and read-only states.
- Verified no unexpected browser console errors, Vite error overlays, or title regressions in the representative lifecycle flow.
- Desktop and mobile lifecycle screenshots were captured at:
  - `/tmp/digital-kids-phase3b2-chromium.png`
  - `/tmp/digital-kids-phase3b2-mobile-chrome.png`

The Browser plugin was not available in this environment, so repository Playwright was used for rendered UI and responsive validation.

## Automated verification

| Check | Result |
| --- | --- |
| Backend `pytest` | **48 passed**; 3 existing framework deprecation warnings |
| React unit tests | **35 passed** across 9 files |
| TypeScript | **Passed** |
| Vite production build | **Passed**; 195 modules transformed |
| Full isolated Playwright | **150 passed, 2 intentionally skipped** in 33.5s |
| Phase 3B-2 Playwright scenarios | **14 passed** across Chromium and mobile Chrome |
| Docker API image build | **Passed** |
| Docker production web image build | **Passed**; TypeScript and Vite build completed in-image |
| `git diff --check` | **Passed** |
| Changed-file credential/private-key pattern scan | **Passed**; no matches |
| High/critical npm audit threshold | **Passed** |

Playwright used the dedicated test API port `8010`, frontend test port `5174`, and its isolated temporary database. It did not use active development data.

No migration command was run because Phase 3B-2 contains no schema or backend change. The accepted active revision was instead verified read-only as `20261113_05`.

## Baseline failures and regression classification

No application regression remains. Two preflight attempts failed for environment reasons before their suites ran: the macOS system Python did not have pytest, so the backend suite was rerun with the repository's previously verified `/opt/anaconda3/bin/python`; and the sandbox initially denied binding local port `8010`, so the unchanged isolated Playwright command was rerun with local-server permission. The three backend deprecation warnings, two moderate React Router advisories, and two intentional mobile Playwright skips are inherited baseline items, not Phase 3B-2 regressions.

## Active SQLite preservation evidence

The active database was not opened by this verification because it had live WAL/SHM companions and open handles from another process. Its main/WAL/SHM files were hashed before and after the automated gates. Counts, revision, integrity, and foreign-key evidence were read only from a temporary copied three-file snapshot at `/tmp/digital-kids-phase3b2-preservation.7ZiPM3`.

| Evidence | Post-test value | Accepted baseline |
| --- | ---: | ---: |
| Users | 31 | 31 |
| Students | 14 | 14 |
| Assessment attempts | 25 | 25 |
| Learning interactions | 11 | 11 |
| Alembic revision | `20261113_05` | `20261113_05` |
| Integrity check | `ok` | `ok` |
| Foreign-key violations | 0 | 0 |
| Main DB SHA-256 | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` | Same |
| WAL SHA-256 | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` | Same pre/post |
| SHM SHA-256 | `75ce086f2d7c565cdc107612a306815ecf50f8d1300dd23e995c3b0402100c34` | Same pre/post |

The recovered active database was not reset, restored, migrated, or used by automated tests. The archived contaminated database remains preserved.

## Known issues and deferred scope

- The two moderate React Router audit advisories are pre-existing and should be addressed in a separately tested dependency update.
- Two existing Playwright cases remain intentionally skipped; neither is a Phase 3B-2 assignment case.
- Authentication remains intentionally memory-only, so a full browser refresh requires reauthentication. This is existing accepted behavior.
- Learner assignment directory/detail/start endpoints and learner assignment UI are deferred to Phase 3C.
- PostgreSQL migration, Phase 3C learner work, notifications, and fabricated dashboard aggregates were not started.

## Phase 3C dependencies

Before Phase 3C learner UI acceptance, define and implement:

1. learner-owned assignment list and detail endpoints;
2. an idempotent assignment start/resume operation;
3. learner authorization and family-ownership concealment rules;
4. mapping from assignment to generated assessment attempt;
5. due-date, cancelled, submitted, and completed learner states;
6. concurrency and retry semantics for start/resume;
7. isolated API, unit, and cross-role end-to-end regression coverage.

## Commit readiness

The Phase 3B-2 implementation is ready for a controlled commit using only these files:

- `README.md`
- `docs/mvp1-integration/02-backend-api-contracts.md`
- `docs/mvp1-integration/phase3b/06-react-screen-integration-matrix.md`
- `docs/mvp1-integration/phase3b/14-phase3b2-react-implementation-and-acceptance.md`
- `frontend/src/App.tsx`
- `frontend/src/api/client.test.ts`
- `frontend/src/api/client.ts`
- `frontend/src/api/types.ts`
- `frontend/src/assignments/assignment.test.ts`
- `frontend/src/assignments/assignment.ts`
- `frontend/src/components/parent-assignments/AssignmentDialog.tsx`
- `frontend/src/components/parent-assignments/AssignmentStatusBadge.tsx`
- `frontend/src/pages/ParentAssignmentDetailPage.tsx`
- `frontend/src/pages/ParentAssignmentFormPage.test.tsx`
- `frontend/src/pages/ParentAssignmentFormPage.tsx`
- `frontend/src/pages/ParentAssignmentsPage.test.tsx`
- `frontend/src/pages/ParentAssignmentsPage.tsx`
- `frontend/src/pages/ParentDashboardPage.tsx`
- `frontend/src/styles/index.css`
- `frontend/src/styles/parent-assignments.css`
- `frontend/tests/parent-assignments.spec.ts`

The unrelated untracked path `docs/mvp1-integration/next-phase-discovery/` must remain excluded. No commit or push was performed.
