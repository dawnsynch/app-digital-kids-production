# Phase 3C-1 assignment and assessment integration

## Reused workflow

Phase 3C-1 is an entry layer over the existing assessment workflow:

1. Parent publication creates and links one validated `AssessmentAttempt` in `ready` state.
2. Learner start changes only Assignment from `assigned` to `started`.
3. Existing `GET /revision/learner/{assessment_id}` serializes learner-safe questions.
4. Existing immutable submit stores answers and atomically changes Assignment to `submitted`.
5. Existing parent mark/review/release remains authoritative.
6. Existing release atomically changes Assignment to `completed`.
7. Existing released-feedback and released-only progress APIs remain authoritative.

## Invariants

- One assignment links to at most one assessment through the existing unique foreign key.
- Start never inserts an assessment or changes `questions_json`, answers, submission state, marking state, or results.
- Assignment and assessment instructional snapshots must match.
- `assigned`, `started`, and published `cancelled` require a linked `ready` assessment.
- `submitted` requires an existing assessment submission/review status.
- `completed` requires released assessment state, release timestamp, and persisted valid result.
- Cancelled assignment assessment retrieval and submission remain blocked with `409`.
- Standalone self-directed assessments without an Assignment continue through the existing Practice workflow unchanged.

## Resume and drafts

The start endpoint is also the retry-safe resume operation: an already-started assignment returns the same assessment and Practice path. A separate continue endpoint and a second answer-draft store are unnecessary.

Unsubmitted answers remain in the current React `PracticeContext` memory. They are not restored across browser refreshes, sign-out, devices, or sessions. Phase 3C-2 must communicate this limitation accurately.

## No migration

Existing Assignment fields and indexes are sufficient. Phase 3C-1 adds no database object, migration, backfill, or active-data operation.
