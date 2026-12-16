# Phase 3B API contracts

## Conventions

- JSON uses snake_case, matching existing FastAPI contracts.
- All endpoints require bearer authentication and explicit role dependencies.
- Parent-scoped missing/unowned IDs return `404` to reduce enumeration. Learner requests for another learner's assignment also return `404`.
- List endpoints use opaque cursor pagination with stable `(updated_at, id)` or `(published_at, id)` ordering.
- Mutations carry a 16–64 character `request_id`; updates also carry `expected_version`.
- Responses include `version`, server-computed indicators, and ISO-8601 UTC timestamps with `Z`/offset.
- `Cache-Control: no-store` is required on authenticated assignment detail/list responses containing child data.

## Shared schemas

```text
AssignmentStatus = draft | assigned | started | submitted | completed | cancelled

AssignmentSummary {
  id, student_id, learner_name, title,
  grade, term, subject, strand, difficulty, question_count,
  status, due_at, is_overdue, is_late_submission,
  assessment_id?, assessment_status?,
  version, published_at?, started_at?, submitted_at?, completed_at?, cancelled_at?,
  created_at, updated_at
}

AssignmentDetail extends AssignmentSummary {
  instructions?,
  allowed_actions: string[]
}

AssignmentPage { items: AssignmentSummary[], next_cursor: string? }
```

`assessment_status` is derived from the linked AssessmentAttempt and may expose `ready`, `submitted`, `marking`, `marking_failed`, `needs_review`, `marked`, or `released`. It does not replace assignment status.

## CBC options

### `GET /parent/assignments/options?student_id={id}`

- **Role:** parent.
- **Response:** learner ID/name/grade, terms, subjects each with strands, difficulties, question counts, and the parent's display timezone identifier.
- **Validation:** current ownership; `404` otherwise.
- **Purpose:** server-authoritative create form options. Implement by extracting current CBC constants into a shared domain module used by Practice and Assignments.

Do not trust values previously loaded by the browser; create/update/publish revalidate them.

## Parent endpoints

### `POST /parent/assignments`

- **Role:** parent.
- **Request:** `{request_id, student_id, term, subject, strand, difficulty, question_count, title?, instructions?, due_local?, due_timezone?}`.
- `due_local` is an ISO local datetime without offset and requires an IANA `due_timezone`; alternatively a future contract may accept `due_at` with explicit offset, but do not accept ambiguous bare timestamps.
- **Response:** `AssignmentDetail`, `201`; identical idempotent replay may return `200` or the original `201` semantics consistently.
- **Errors:** `400` invalid CBC/timezone/nonexistent local time, `404` learner, `409` idempotency conflict, `422` schema.
- **Guarantee:** parent ID and grade are server-derived.

### `GET /parent/assignments`

- **Role:** parent.
- **Filters:** `student_id`, `status`, `subject`, `due=overdue|upcoming|none`, `cursor`, `limit` (default 20, max 50).
- **Response:** `AssignmentPage`, newest updated first.
- **Validation:** filtered learner must be owned or `404`; unsupported filter `422`.

### `GET /parent/assignments/{assignment_id}`

- **Role:** owning parent.
- **Response:** `AssignmentDetail` plus a minimal `linked_assessment` summary and links/IDs required to open existing assessment review.
- **Errors:** `404` nonexistent/unowned, `503` broken invariant.

### `PATCH /parent/assignments/{assignment_id}`

- **Role:** owning parent.
- **Request:** `{expected_version, title?, instructions?, student_id?, term?, subject?, strand?, difficulty?, question_count?, due_local?, due_timezone?, clear_due_date?}` with at least one change.
- **Response:** updated `AssignmentDetail`.
- **Validation:** state-specific edit matrix; CBC revalidation; timezone rules.
- **Errors:** `404`, `409` stale version/ineligible state, `422` malformed or contradictory due fields.
- **Idempotency:** compare-and-set makes an exact retry with the old version return `409`; clients then reload. A separate request ID is unnecessary for a pure versioned patch.

### `POST /parent/assignments/{assignment_id}/publish`

- **Role:** owning parent.
- **Request:** `{request_id, expected_version}`.
- **Response:** `AssignmentDetail` with `status=assigned` and `assessment_id`.
- **Validation/transition:** draft only; current ownership; CBC revalidation; generation limits.
- **Errors:** `409` stale/invalid transition or conflicting idempotency key, `429` generation limit, `503` safe generation failure.
- **Idempotency:** same request returns the same linked assessment; no duplicate AI call or attempt.

### `POST /parent/assignments/{assignment_id}/cancel`

- **Role:** owning parent.
- **Request:** `{request_id, expected_version, reason?}`; reason bounded plain text and optional.
- **Response:** cancelled `AssignmentDetail`.
- **Validation:** draft/assigned/started only; linked assessment must remain `ready`.
- **Errors:** `404`, `409` submitted/completed/stale/race.
- **Idempotency:** same request returns same cancellation; already cancelled with another key returns current state or `409` according to documented client behavior. Prefer returning current cancelled state when the same parent repeats an equivalent action.

## Learner endpoints

### `GET /learner/assignments`

- **Role:** learner.
- **Filters:** `status`, `due=overdue|upcoming|none`, `cursor`, `limit` (default 20, max 50).
- **Scope:** `student_id` comes only from the authenticated learner identity.
- **Visibility:** published history only (`assigned`, `started`, `submitted`, `completed`, `cancelled`); never drafts.
- **Response:** page ordered by active priority then due/published time, with an implementation-defined stable cursor. Simpler acceptable MVP ordering is `published_at DESC, id DESC` plus explicit derived flags.

### `GET /learner/assignments/{assignment_id}`

- **Role:** linked learner.
- **Response:** learner-safe `AssignmentDetail`; no parent ID, audit metadata, expected answers, marking guide, or unreleased result.
- **Errors:** `404` nonexistent/other learner/draft; `503` broken invariant.

### `POST /learner/assignments/{assignment_id}/start`

- **Role:** linked learner.
- **Request:** `{request_id}`.
- **Response:** `{assignment: AssignmentDetail, assessment_id, practice_path}` where the path is informational and the React router constructs navigation safely.
- **Transition:** assigned → started; started replay is idempotent.
- **Errors:** `404`, `409` cancelled/submitted/completed, `503` unavailable assessment.

### Existing assessment endpoints reused

- `GET /revision/learner/{assessment_id}` — load safe questions; add reverse assignment visibility/cancellation guard.
- `POST /revision/learner/{assessment_id}/submit` — existing idempotent submission; atomically advance linked Assignment.
- `GET /revision/learner/{assessment_id}/submission` — unchanged receipt, assignment-aware ownership.
- `GET /revision/learner/{assessment_id}/feedback` — unchanged release protection.

Self-directed assessments without an Assignment link continue to work exactly as today.

## Parent assessment workflow reused

- `GET /revision/parent/assessments/{assessment_id}`
- `POST .../mark`
- `POST .../review`
- `POST .../release`

Parent assignment detail links to these contracts. Release must atomically complete a linked Assignment. Existing marking permission and unreleased-feedback rules are unchanged.

## Error model

Continue the existing `{ "detail": "safe message" }` response shape for MVP 1.

| Code | Meaning |
|---|---|
| `400` | Semantically invalid CBC selection, timezone, or due instant |
| `401` | Missing, expired, revoked, or invalid token |
| `403` | Authenticated wrong role at a route boundary |
| `404` | Resource absent or not in caller's ownership scope |
| `409` | Stale version, invalid transition, cancellation/submission race, or idempotency conflict |
| `422` | Pydantic shape/range validation failure |
| `429` | Generation rate limit |
| `503` | Safe generation failure or persisted invariant/content unavailable |

Do not reveal whether an assignment ID belongs to another family. Do not return provider diagnostics.

## Idempotency payload matching

For create and action requests, store or deterministically hash the normalized semantic payload alongside the request key if needed. A key replay is successful only when actor, target, action, and normalized payload match. Global unique keys are acceptable because clients use cryptographically random UUID-derived values; server logic must still verify actor/target before returning a replayed resource.
