# Phase 3B-1 final stabilization and acceptance

## Decision

**GO for a controlled Phase 3B-1 commit.** The recovered active SQLite database remained unchanged during final verification. The published-assignment editing defect is fixed, assignment invariants remain covered, and all required automated gates pass. No commit was created.

## Fixed defect

Successful publication intentionally retains `publish_request_id` so replaying the same publish action returns the linked assessment. The edit endpoint previously interpreted any retained publish key as an active reservation and returned HTTP 409 for every published assignment edit.

The guard now blocks edits only when a `draft` has an active publication reservation. An `assigned` assignment can edit title, instructions, and due date as designed. The fix preserves:

- publish replay idempotency and the original `publish_request_id`;
- the single linked `AssessmentAttempt`;
- optimistic version checks and compare-and-set updates;
- the prohibition on post-publication CBC configuration changes;
- append-only `assignment_edited` audit history; and
- lifecycle immutability after submission, completion, or cancellation.

## Recovery evidence

Read-only checks after all automated tests returned:

| Evidence | Result |
|---|---|
| Active users | 31 |
| Active students | 14 |
| Active assessment attempts | 25 |
| Active learning interactions | 11 |
| SQLite integrity | `ok` |
| Foreign-key violations | 0 |
| Alembic revision | `20261113_05` |

The archived contaminated database remains at `/private/tmp/dk-discovery-snapshot.UbQKDP/active.db`, accompanied by `active.db-shm` and `active.db-wal`. The archived main database is readable, has integrity `ok`, has zero foreign-key violations, and has SHA-256 `4ebcc698dfedc4a2f7bd07d8c91d9b7877e9bd774bd5ab7530e89bbfd8ab30e3`. It was not restored, reset, migrated, or otherwise modified.

## Acceptance test results

| Gate | Result |
|---|---|
| Assignment backend regression | 12 passed |
| Complete backend pytest | 48 passed; 3 known framework deprecation warnings |
| React unit tests | 25 passed across 6 files |
| TypeScript | passed (`tsc -b --noEmit`) |
| Production frontend build | passed; 189 modules transformed |
| Isolated Playwright desktop/mobile | 136 passed; 2 intentional mobile skips |
| Fresh migration upgrade | passed |
| Disposable downgrade/re-upgrade | passed |
| Archived-copy migration rehearsal | passed; counts preserved, integrity `ok`, zero foreign-key violations |
| Git whitespace review | passed |
| Changed-file secret pattern review | passed; no embedded production secret found |

Playwright defaults to web port 5174 and API port 8010, rejects invalid or equal ports, uses Vite `--strictPort`, does not reuse an existing server, and creates a unique temporary SQLite database outside the application `data/` directory. The final run used `/opt/anaconda3/bin/python` through `PYTHON_EXECUTABLE`; the database remained disposable.

## Expanded regression coverage

The assignment suite now covers cross-parent concealment across options, filters, detail, edit, publish, and cancel; learner-role rejection; extra-field schema rejection; exact IANA-to-UTC conversion; ambiguous and nonexistent local times; stable scoped cursor pagination; known-failure replay without a second provider call; new-key recovery with one persisted attempt; successful published-field edits; stale version rejection; immutable published CBC configuration; simultaneous publication; simultaneous same-version edits; and simultaneous cancellation/submission.

## Review findings and remaining risks

- The migration is additive: it creates only assignment and assignment-audit tables, constraints, and indexes. Fresh, copy, downgrade, and re-upgrade rehearsals passed on disposable databases.
- No question, answer, marking guide, JWT, PIN, provider diagnostic, or cancellation free text is stored in assignment audit metadata.
- External AI billing cannot be exactly-once after an unknown network outcome; persistence remains exactly-once under tested retries and concurrency.
- Publication is synchronous and bounded by the provider timeout.
- SQLite write serialization remains an operational scaling limit despite compare-and-set correctness.
- Two previously identified moderate React Router advisories remain outside this phase and require a separately tested major-version upgrade.
- FastAPI startup-event and TestClient/httpx deprecation warnings remain non-blocking maintenance work.

## Files eligible for the controlled commit

The controlled Phase 3B-1 commit may include exactly these implementation groups:

- `README.md`
- `backend/app/access.py`
- `backend/app/config.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/routes/assessment_workflow.py`
- `backend/app/routes/assignments.py`
- `backend/app/routes/revision.py`
- `backend/app/schemas.py`
- `backend/app/services/assignments.py`
- `backend/app/services/cbc_curriculum.py`
- `backend/app/services/practice_generation.py`
- `docs/mvp1-integration/02-backend-api-contracts.md`
- `docs/mvp1-integration/phase3b/01-existing-assignment-capability-assessment.md` through `13-final-stabilization-and-acceptance.md`
- `frontend/playwright.config.ts`
- `migrations/versions/20261113_05_phase3b_assignment_foundation.py`
- `tests/test_assignments.py`

Do not include `docs/mvp1-integration/next-phase-discovery/` in this controlled commit; it is a separate untracked discovery workstream. Do not include active databases, temporary acceptance databases, Playwright output, frontend build output, cache files, or environment files.
