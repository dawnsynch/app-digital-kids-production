# Phase 3B testing and acceptance criteria

## Test environment rules

- Backend tests use a new isolated SQLite database per test, following `tests/conftest.py`.
- Mock AI is mandatory; provider/network calls are not used in deterministic suites.
- Use an injectable clock for deadlines and stale generation reservations.
- Unit tests do not read or mutate `data/digital_kids_assistant.db`.
- Frontend unit tests mock the typed API client and use real route guards/providers where ownership/role behavior matters.
- Playwright uses seeded test data or API setup in an isolated test database, never sample counts hardcoded into production UI.
- Existing test suites are additive gates; no tests may be removed or weakened to pass Phase 3B.

## Backend test plan

### Model and migration

- upgrade from `20261110_04` creates tables, FKs, checks, unique constraints, and expected indexes;
- upgrade a restored legacy-shaped SQLite copy without changing existing assessment/interaction rows;
- `PRAGMA foreign_key_check` and `PRAGMA integrity_check` pass;
- downgrade works on a disposable copy;
- unique assessment link and idempotency keys reject duplicates;
- existing unassigned assessments remain readable and functional.

### Create and validation

- parent creates a draft for each supported grade/valid CBC combination;
- grade is derived from Student despite forged client fields;
- unsupported subject/grade, strand/subject, term, difficulty, and count fail safely;
- missing/long title/instructions behavior matches schema;
- unowned learner is concealed;
- learner/admin/wrong role cannot create;
- identical request replay returns one row; conflicting replay returns `409`.

### Draft edit and publish

- all draft fields update with matching version;
- empty patch and stale version fail;
- publish creates exactly one ready AssessmentAttempt with matching snapshot;
- generated learner payload excludes expected answers/marking guides;
- repeated publish returns same assignment/assessment and invokes mock generator once;
- concurrent publish creates no duplicate assessment;
- malformed generation and provider exception leave draft, no ready orphan, safe `503`, and failure audit;
- rate limit behavior is parent/learner scoped as approved;
- assigned CBC configuration cannot be edited.

### Learner visibility and start

- learner sees own published assignments, never drafts;
- cross-parent and sibling isolation for list/detail/start;
- token-derived learner ignores/rejects forged identifiers;
- start transitions once and returns same assessment on duplicate/concurrent calls;
- late start flag uses server clock;
- cancelled assignment cannot start or use direct assessment URL;
- started assignment can reopen same assessment; no second attempt is made.

### Due dates

- Nairobi and at least one DST-observing IANA zone convert correctly;
- invalid, ambiguous, and nonexistent local times follow contract;
- missing due date never overdue;
- exact deadline is on time, after deadline is late;
- late start/submission remains allowed and audited;
- started due date may only be extended;
- submitted due date is immutable;
- browser/client-supplied “now” is ignored.

### Submission/cancellation concurrency

- submission atomically advances assessment and assignment and writes both audits;
- duplicate submission changes assignment once;
- cancel before start and after start while assessment ready succeeds;
- cancel after submission fails;
- controlled concurrent cancel/submit admits one outcome only;
- if cancel wins, no answers are persisted; if submit wins, cancellation fails;
- stale parent ownership blocks cancellation.

### Marking, review, release, feedback

- existing marking failure/retry remains intact for linked assignments;
- review and release permissions unchanged;
- release atomically completes assignment once;
- learner feedback stays forbidden until release;
- released result and score remain sourced from AssessmentAttempt;
- Phase 2C includes linked released assessment once and formulas are unchanged.

### Sessions and security

- missing, malformed, expired, revoked, inactive, wrong-audience, wrong-role, and stale learner-version tokens fail;
- enumeration of sequential assignment IDs leaks no ownership information;
- cross-actor idempotency key replay does not expose another resource;
- pagination cursors cannot cross ownership/filter scope;
- audit contains safe metadata and excludes questions, answers, tokens, PINs, and provider detail.

## Frontend unit test plan

- API client constructs each path, body, filter, cursor, and auth request correctly;
- assignment types distinguish assignment and assessment status;
- parent directory handles loading, empty, error/retry, filters, pagination, and real counts;
- create form loads learner-dependent options and resets invalid strand;
- create request ID remains stable across network retry;
- stale version prompts reload and does not overwrite local state;
- publish loading, failure, retry, and success navigation;
- detail renders only server `allowed_actions`;
- due display includes exact date/time/timezone plus derived label;
- learner list/detail maps assigned/start, started/continue, submitted/waiting, completed/feedback, cancelled/read-only;
- assignment entry loads the existing Question Player;
- identity logout clears assignment and Practice state;
- stale async response from a previous learner/filter is ignored.

## Playwright journeys

1. Parent signs in, selects owned learner, creates draft, edits, publishes, and sees it in directory.
2. Parent cannot select or submit an unowned learner through a crafted request.
3. Learner signs in, sees assignment, opens detail, starts, answers, reviews, and submits.
4. Learner reloads a started assignment and continues the same assessment.
5. Parent sees submitted state, opens existing assessment review, marks, reviews, and releases.
6. Learner sees completed assignment and released feedback.
7. Parent extends an eligible due date and learner sees the updated exact time.
8. Late assignment displays overdue and accepts a late submission.
9. Parent cancellation removes start/continue ability and stale practice URL is rejected.
10. Generation failure shows retryable parent copy and does not expose assignment to learner.
11. Expired/revoked parent and learner sessions redirect/sign out consistently.
12. Empty parent and learner assignment states make no fabricated claims.

Run desktop and mobile projects. Explicitly inspect 1440, 1280, 768, and 390 layouts for directory, form, detail, Question Player context, error, and empty states.

## Acceptance criteria

### Data and lifecycle

- One parent-owned Assignment row targets one Student and links at most one AssessmentAttempt.
- All transitions follow the approved matrix with versioned compare-and-set.
- Overdue is derived; late work is accepted and labelled.
- No duplicate assignment, AI generation, attempt, transition audit, or completion occurs under replay/concurrency.

### Security

- Cross-parent and sibling access is blocked by backend queries.
- Cancelled assignments cannot be reached through direct assessment URLs.
- Unreleased feedback remains protected.
- Token revocation/expiry behavior remains intact.
- Admin receives no new unrestricted child-record surface.

### Reuse

- Existing question generation/mock, Question Player, submission, marking, review, release, feedback, and Phase 2C analytics are reused.
- No second scoring or marking engine exists.
- Self-directed Practice continues to work for assessments without assignments.

### UX

- Parent can save draft, publish, filter, edit eligible data, cancel, and open linked review.
- Learner can see, start/continue, submit, track state, and view released feedback.
- Counts and indicators derive from API records.
- Accessible loading/error/empty states and responsive layouts pass.

### Quality gates

- backend pytest passes with new assignment tests;
- React unit suite passes with new assignment coverage;
- Playwright desktop/mobile suite passes with only documented intentional skips;
- TypeScript and Vite production build pass;
- development and production Docker builds pass;
- migrated SQLite copy passes integrity and foreign-key checks;
- npm audit has no newly introduced high/critical finding;
- repository is clean except intended Phase 3B implementation/docs.

Do not record specific future pass counts in completion reports until the implementation suites have actually run.
