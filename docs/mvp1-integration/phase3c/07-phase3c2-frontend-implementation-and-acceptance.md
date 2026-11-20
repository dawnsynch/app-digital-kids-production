# Phase 3C-2 learner assignment frontend implementation and acceptance

Date: 20 November 2026
Branch: `main`
Baseline: `33a8354` (`feat(assignments): implement phase 3c-1 learner APIs`)

## Decision

**Phase 3C-2: GO for controlled review and commit.**

The learner can browse only their published assignments, inspect details, start or resume the existing linked assessment, submit through the established Question Player, see an authoritative submission receipt, and view feedback only after parent release. The complete parent → learner → parent → learner workflow passed isolated desktop and mobile browser tests.

Phase 3C-3 and production/pilot release remain separate milestones and were not started.

## 1. Implementation summary

- Added protected learner assignment directory and detail routes.
- Added typed learner assignment DTOs and API client methods.
- Added status, subject, due-state and cursor filters with bounded pages.
- Prevented stale filter responses from replacing newer state and de-duplicated cursor pages by assignment ID.
- Added learner-only Assignments navigation to the existing application shell.
- Retained one start request ID across uncertain retries and navigated only to the Practice path returned by the backend.
- Reused `PracticeContext`, the Question Player, immutable submission workflow and released-feedback endpoint.
- Added assignment title context, authoritative submission time and return-to-assignments navigation to existing Practice receipt/feedback states.
- Corrected a pre-existing Practice setup race by making initialization depend on primitive query values instead of a `URLSearchParams` object. This preserves a learner-selected strand under full parallel browser load.
- Added no assessment engine, question generator, marking engine, progress calculation, persistent token store or server-side answer draft.

## 2. Route inventory

| React route | Access | Purpose |
|---|---|---|
| `/learner/assignments` | Active learner session | Filtered, cursor-paginated assignment directory |
| `/learner/assignments/:assignmentId` | Owning learner | Safe assignment detail and server-permitted action |
| `/learner/practice/:assessmentId` | Active learner session | Existing Question Player, submission receipt and released feedback |

All assignment routes are nested under the existing `LearnerRoute` and `AppLayout` protection.

## 3. API integration mapping

| UI action | API |
|---|---|
| List/filter/load more | `GET /api/learner/assignments` |
| Read assignment | `GET /api/learner/assignments/{assignment_id}` |
| Start/continue | `POST /api/learner/assignments/{assignment_id}/start` with `{request_id}` |
| Load linked questions | Existing `GET /api/revision/learner/{assessment_id}` |
| Submit immutable answers | Existing `POST /api/revision/learner/{assessment_id}/submit` |
| Read submission receipt | Existing learner assessment/submission behavior |
| Read released feedback | Existing `GET /api/revision/learner/{assessment_id}/feedback` |

No UI call sends `student_id`, `learner_id` or `parent_id`. Authentication remains the in-memory bearer token supplied by the established API client.

## 4. Reused Practice functionality

The implementation reuses `PracticeContext.loadAssessment`, question navigation, in-memory drafts, stable submission request IDs, immutable submission, receipt rendering and released-feedback rendering. Assignment start never invokes learner generation. It uses only the `practice_path` returned by the Phase 3C-1 start response.

Unsubmitted drafts remain memory-only. Refresh, another device or another learner session cannot restore them; no new persistence was added.

## 5. Lifecycle handling

| Backend state/action | Frontend behavior |
|---|---|
| `assigned` / `start` | Show Start Assignment; POST start with one retained request ID |
| `started` / `continue` | Safely replay start and resume the same assessment |
| `submitted` / `view_submission` | Open locked submission receipt; no answer editing |
| `completed` / `view_feedback` | Open existing released-feedback view |
| `cancelled` / none | Read-only detail; no assessment navigation |

Overdue work is labelled but remains startable. Late submission is labelled only from backend data. `409` and `503` start outcomes retain the request ID, show safe copy and reload authoritative detail before another attempt.

## 6. Security controls

- Existing learner role/session route guard protects both new pages.
- Backend ownership remains authoritative; the UI never supplies learner identity.
- API client clears the in-memory session on authenticated `401` responses.
- Local page and Practice state unmounts/clears on session or identity changes.
- `404` copy does not reveal another learner's assignment.
- `503` copy does not reveal provider or persistence internals.
- Answer keys, parent audit records and unreleased feedback are not rendered by assignment pages.
- Parent tokens, sibling learners and other families remain rejected by backend regression and browser/API tests.
- Changed-file credential scan found no private key, OpenAI key or GitHub token patterns.

## 7. Responsive UI verification

Repository Playwright was used because the Browser plugin was unavailable. The flow was verified using desktop Chromium and the Pixel 5 mobile profile. Both rendered the assignment journey without horizontal overflow, Vite overlays or relevant console errors. Screenshots:

- `/tmp/digital-kids-phase3c2-chromium.png`
- `/tmp/digital-kids-phase3c2-mobile-chrome.png`

The learner sidebar exposes Assignments on desktop and through the existing mobile navigation drawer. Existing mobile bottom navigation remains unchanged.

## 8. Automated results

| Gate | Final result |
|---|---|
| Backend regression | **55 passed**, 3 inherited framework deprecation warnings |
| React unit suite | **45 passed across 12 files** |
| TypeScript | Passed |
| Vite production build | Passed; 198 modules transformed |
| Focused Phase 3C-2 Playwright | **4 passed** across desktop and mobile |
| Full isolated Playwright | **154 passed, 2 intentionally skipped** |
| API Docker image | Passed; `digital-kids-phase3c2-api-check` |
| Production web Docker image | Passed; TypeScript/Vite completed in-image |
| Dependency audit high/critical threshold | Passed |
| `git diff --check` | Passed |
| Changed-file credential scan | Passed; no matches |

Initial non-application failures and their classification:

1. The first Playwright command stopped before tests because macOS system Python lacked `uvicorn`; it passed with the repository's verified `/opt/anaconda3/bin/python`.
2. The first focused workflow timed out because its test deep-linked before the parent login redirect settled. Adding an explicit dashboard URL wait corrected test synchronization.
3. The first full suite produced 153 passes, 2 skips and one Practice strand reset under parallel load. Primitive effect dependencies corrected the real UI race; the focused workflow and subsequent full suite passed.

`npm audit --audit-level=high` passed the requested threshold. Two inherited moderate React Router advisories remain; their available automatic fix requires a breaking React Router 7 upgrade and was intentionally not applied in this milestone.

## 9. Active database preservation

Playwright used ports `5174/8010`, `APP_ENV=test`, mock AI, strict port binding, no server reuse and a newly generated temporary SQLite database outside `data/`.

The active hashes remained identical before and after all gates:

| File | SHA-256 |
|---|---|
| `data/digital_kids_assistant.db` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` |
| `data/digital_kids_assistant.db-wal` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` |
| `data/digital_kids_assistant.db-shm` | `75ce086f2d7c565cdc107612a306815ecf50f8d1300dd23e995c3b0402100c34` |

A copied read-only snapshot at `/tmp/digital-kids-phase3c2-post.Tq2yJO/active.db` reported 31 users, 14 students, 25 assessment attempts, 11 learning interactions, Alembic `20261113_05`, integrity `ok` and zero foreign-key violations. No migration or active database write was performed.

## 10. Remaining issues

- Unsubmitted answer drafts remain memory-only by approved design.
- Full refresh requires learner reauthentication because credentials intentionally remain memory-only.
- Two moderate React Router advisories require a separately approved breaking dependency upgrade.
- Two inherited mobile Playwright scenarios remain intentionally skipped.
- Phase 3C-3 operational acceptance, deployment hardening and pilot/privacy gates remain outstanding.

## 11. Parent-to-learner UAT scenarios

1. Parent creates a draft, publishes it and confirms one generated assessment.
2. Owning learner signs in with the parent-authorized handoff and PIN.
3. Learner opens Assignments and sees only their published activity.
4. Learner filters the directory, opens details and checks title, topic, instructions, deadline and status.
5. Learner starts the activity and confirms the existing five questions load.
6. Learner exits/reopens and confirms Continue returns to the same assessment without regenerated questions.
7. Learner enters answers, reviews them, confirms final submission and sees the locked receipt/title/submission time.
8. Parent signs in, opens the submitted assessment, marks it, confirms review and releases feedback.
9. Learner signs in again, sees Feedback Available and opens the released result.
10. A sibling/other-family learner guesses the assignment ID and receives concealed `404` behavior.
11. Parent cancels an eligible assignment; the learner sees read-only cancellation and cannot start it.
12. Completed/submitted work cannot be edited or resubmitted.
13. Repeat the core directory/detail/start/feedback journey at desktop and mobile widths and confirm no overflow or console error.

## 12. Commit boundary

Commit only the reviewed Phase 3C-2 React, test and acceptance-report files. Keep `docs/mvp1-integration/next-phase-discovery/` excluded. No commit or push was performed.
