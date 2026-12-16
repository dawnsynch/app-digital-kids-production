# Phase 3B-1 backend implementation and verification

## 1. Implementation summary

Phase 3B-1 implements the backend foundation for parent-managed CBC Practice assignments. The implementation adds a dedicated assignment aggregate, append-only assignment audit, parent options/create/list/detail/edit/publish/cancel APIs, publish-time reuse of the existing Practice generator, assignment-aware cancellation protection on learner assessment access, and atomic assignment synchronization on submission and release.

No React assignment screen, learner assignment directory/start endpoint, notification service, scheduler, recommendation engine, new question engine, or new marking engine was added.

Two discovery sequencing statements required an explicit resolution. The controlled backlog places learner submission/release integration in later milestones, while the Phase 3B-1 implementation prompt requires cancellation-after-submission enforcement, late submission, assessment consistency, and existing workflow regression. Phase 3B-1 therefore includes only the narrow reverse guard and atomic submission/release synchronization needed to satisfy those backend invariants; learner assignment discovery and start APIs remain deferred. The discovery model does not add payload-hash columns, so create idempotency compares the normalized semantic request with the persisted assignment fields. Publish failures retain the failed request key: replaying that key returns the same safe failure, while a new semantic publish action records recovery and may retry.

## 2. Assignment schema

`assignments` stores parent and learner foreign keys, the unique optional assessment link, create/publish/start/cancel idempotency keys, the snapshotted CBC configuration, optional UTC deadline, lifecycle status, optimistic version, and transition timestamps. Database checks constrain grade, term, question count, difficulty, lifecycle status, and positive versions. Composite indexes support parent directories, parent learner filters, and learner deadline/status lookup.

`assignment_audit_events` stores assignment/actor references, role snapshot, controlled event type, previous/new state, resulting version, request correlation, bounded safe metadata, and UTC timestamp. It stores no questions, answers, marking content, JWTs, PINs, provider diagnostics, or cancellation free text.

`LearningInteraction.assignment_json` is unchanged. Scores, questions, answers, results, and feedback remain solely on `AssessmentAttempt`.

## 3. Alembic migration

Revision `20261113_05` follows `20261110_04` and creates only `assignments`, `assignment_audit_events`, their constraints, foreign keys, uniqueness guarantees, and measured indexes. There is no backfill and no change to legacy assessments or interactions.

Verification used disposable databases only:

- fresh SQLite upgrade to `20261113_05`: passed;
- restored copy upgrade from `20261110_04`: passed;
- copied row counts preserved: 31 users, 14 students, 25 assessment attempts, 11 learning interactions;
- `PRAGMA integrity_check`: `ok`;
- `PRAGMA foreign_key_check`: no rows;
- disposable downgrade to `20261110_04` and re-upgrade: passed;
- expected assignment tables, unique auto-indexes, and three directory/deadline indexes present.

The recovery was completed before final stabilization. The active database is now at `20261113_05` with 31 users, 14 students, 25 assessment attempts, and 11 learning interactions; `PRAGMA integrity_check` is `ok` and `PRAGMA foreign_key_check` returns no rows. Final automated tests used only temporary databases, and the same active counts remained unchanged afterward.

The contaminated database remains archived, without modification, at `/private/tmp/dk-discovery-snapshot.UbQKDP/active.db` with its `-shm` and `-wal` companions. Its main-file SHA-256 is `4ebcc698dfedc4a2f7bd07d8c91d9b7877e9bd774bd5ab7530e89bbfd8ab30e3`.

## 4. Final API contracts

All routes require an active parent token and return `Cache-Control: no-store` for assignment data:

| Method | Path | Purpose |
|---|---|---|
| GET | `/parent/assignments/options?student_id=` | Owned learner and authoritative CBC options |
| POST | `/parent/assignments` | Idempotent draft creation |
| GET | `/parent/assignments` | Owned, filtered, stable cursor page; limit 1–50 |
| GET | `/parent/assignments/{id}` | Owned detail and minimal linked-assessment summary |
| PATCH | `/parent/assignments/{id}` | Versioned state-eligible edit |
| POST | `/parent/assignments/{id}/publish` | Versioned idempotent publish/generation |
| POST | `/parent/assignments/{id}/cancel` | Versioned idempotent pre-submission cancellation |

Mutation schemas forbid extra fields. Parent identity is token-derived; grade is Student-derived. Unowned learners and assignments return concealed `404`. CBC/timezone semantics use `400`, malformed shapes use `422`, stale versions/transitions/idempotency conflicts use `409`, rate limits use `429`, and safe generation/invariant failures use `503`.

## 5. Lifecycle transitions

Implemented parent and workflow transitions are:

`none → draft → assigned → submitted → completed`

and `draft|assigned|started → cancelled` before submission. The `started` model/edit/cancel rules are present for the future learner start endpoint, but Phase 3B-1 intentionally does not expose that endpoint. Existing learner submission defensively supports `assigned → submitted`, sets the first-start timestamp, and preserves the one-attempt contract.

Draft fields are fully editable. Assigned edits are limited to title, instructions, and due date. Started edits are limited to instructions and deadline extension. Submitted/completed/cancelled assignments are immutable. Every mutation increments `version` through a conditional update.

## 6. Publishing and idempotency design

CBC subjects, strands, terms, difficulties, counts, and validation now live in a shared curriculum service. Self-directed Practice and assignment publishing use the same complete internal question validator.

Publish uses three boundaries:

1. A short transaction validates ownership/version/configuration and stores the unique publish reservation plus `assignment_publish_requested`.
2. The provider/mock call runs with no SQLite write transaction held.
3. A short transaction validates the reservation, inserts one ready `AssessmentAttempt`, links it uniquely, transitions the assignment to `assigned`, and writes both assessment and assignment audit events.

Concurrent publish requests cannot create two attempts. A successful request replay returns the same linked attempt. Known generation failure leaves the assignment in `draft`, creates no ready attempt, and records safe failure. The same failed request key does not invoke the provider again; a new key records recovery and may retry. Stale interrupted reservations can be reclaimed after the configured timeout.

An external provider can accept a billable call and then lose the response. After the stale timeout, recovery may require another provider call. The platform guarantees one persisted ready assessment under supported retries/concurrency, not exactly-once external billing.

## 7. Failure and recovery behavior

- Invalid generated structure or provider exception: safe `503`, draft retained, no assessment linked, safe failure audit.
- Known failed-key replay: same safe `503`, no second call.
- New publish action after known failure: audited recovery and retry.
- In-progress reservation: `409` rather than duplicate generation.
- Stale reservation: compare-and-set recovery after timeout.
- Stale version or state: `409` and reload copy.
- Cancelled linked assessment: learner retrieval/submission returns `409`; generated history remains preserved.
- Submission/cancellation race: exactly one conditional transaction wins; a cancellation winner stores no answers, while a submission winner prevents cancellation.

## 8. Authorization and ownership

Every parent query binds both `Assignment.parent_id` and current `Student.parent_id` to the authenticated parent. IDs alone grant no access. Cross-parent creation/filter/detail/edit/publish/cancel is concealed. Learner and admin roles do not inherit parent assignment management.

Linked assessment ownership cannot be redirected because the assessment snapshot is built from the assignment's server-owned learner and CBC fields. Learner-safe assessment serialization remains unchanged and strips expected answers and marking guides. Existing parent-only marking and unreleased feedback protection remain in force.

## 9. Audit history

Implemented events include creation, edit/deadline extension, publish requested, publish failed, publish recovered, published, submitted, cancelled, and completed. State and successful transition audit commit together. Replays do not duplicate successful transitions. Metadata is limited to changed field names, due-date values/timezone, safe failure/recovery category, late flag, linked assessment ID, and boolean cancellation-reason presence.

## 10. Testing results

| Gate | Result |
|---|---|
| Pre-change backend baseline | 36 passed |
| Final backend pytest | 48 passed; 3 framework deprecation warnings |
| Assignment backend tests | 12 passed, including publish/edit, ownership, timezone, pagination, retry, and concurrency regressions |
| React unit tests | 25 passed across 6 files |
| TypeScript | passed (`tsc -b --noEmit`) |
| Vite production build | passed; 189 modules transformed |
| Playwright isolated desktop/mobile | 136 passed, 2 intentional mobile skips |
| Development Docker build | API and web images passed |
| Production-style Docker build | API and Nginx web images passed |
| Fresh/copy migration and downgrade/re-upgrade | passed |
| npm audit at high threshold | passed high/critical gate; 2 existing moderate React Router advisories remain |
| Git whitespace/OpenAPI checks | passed; assignment paths present in 65-path OpenAPI document |
| Active DB preservation | passed; 31/14/25/11 unchanged, integrity `ok`, zero foreign-key violations, revision `20261113_05` |

The first non-isolated Playwright attempt produced 134 passes, 2 failures, and 2 skips because it reused the running Docker frontend and therefore the wrong API. The final Playwright config uses dedicated defaults (web 5174, API 8010), strict port binding, a temporary SQLite database outside `data/`, and no server reuse; the complete isolated rerun passed 136/2.

## 11. Known risks

- External-provider billing cannot be exactly-once after an unknown network outcome.
- Publish is synchronous and bounded by the provider timeout.
- SQLite serializes writes; the compare-and-set design is correct, but sustained production write concurrency remains an operational limit.
- Two moderate React Router advisories require a separately tested breaking major upgrade; no dependency was added in Phase 3B-1.
- Framework warnings remain for FastAPI startup events and the current TestClient/httpx bridge.

## 12. Phase 3B-2 dependencies

Phase 3B-2 may add only the approved parent React assignment directory, create/edit form, and detail/publish/cancel journey against these contracts. It must preserve stable action request IDs, returned versions, cursor/filter scope, exact timezone display, and server-provided `allowed_actions`. Learner assignment list/detail/start, Question Player assignment context, and parent dashboard assignment counts remain separate controlled milestones.

Before Phase 3B-2 validation, preserve the recovered active database and keep all automated tests on disposable databases and dedicated ports.

## 13. Recommendation

**GO for a controlled Phase 3B-1 commit and formal acceptance.** Recovery evidence, regression gates, isolated browser testing, migration verification, and final diff/security review are complete. This recommendation does not authorize Phase 3B-2 implementation or an automatic commit.
