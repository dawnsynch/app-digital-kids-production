# Phase 3C-1 learner assignment API contracts

## Conventions

- Actual backend prefix: `/learner/assignments` (the Vite proxy exposes it as `/api/learner/assignments`).
- Authentication: `Authorization: Bearer <learner_access_token>`.
- The token must use learner audience/type and map to an active, unrevoked server-side learner session.
- No endpoint accepts authoritative `student_id`, `learner_id`, or `parent_id` input.
- Child-data responses include `Cache-Control: no-store`.
- Error bodies retain the existing `{ "detail": "safe message" }` shape.

## `GET /learner/assignments`

Query parameters:

| Parameter | Contract |
|---|---|
| `status` | Optional: `assigned`, `started`, `submitted`, `completed`, `cancelled` |
| `subject` | Optional exact subject match, case-insensitive, maximum 120 characters |
| `due` | Optional: `overdue`, `upcoming`, `none` |
| `cursor` | Optional opaque cursor, maximum 512 characters |
| `limit` | Default 20; minimum 1; maximum 50 |

Ordering is deterministic: `published_at DESC, id DESC`. Drafts and cancelled-before-publish drafts are absent. Invalid/orphaned assignment-assessment rows are excluded. Published cancellations remain read-only history.

Response: `LearnerAssignmentPage { items, next_cursor }`.

Each item contains assignment identity/title/configuration, exact UTC timestamps, assignment and assessment status, overdue/late flags, started/submitted/feedback booleans, permitted assessment ID, and `next_action`. It contains no parent ID, learner name, audit data, answers, marking result, or provider metadata.

## `GET /learner/assignments/{assignment_id}`

Returns `LearnerAssignmentDetail`, adding instructions and `allowed_actions`.

- Other learner, sibling, missing, and draft IDs return concealed `404`.
- Broken persisted assignment/assessment invariants return safe `503`.
- Published cancellations return read-only detail with no assessment ID or action.

## `POST /learner/assignments/{assignment_id}/start`

Request:

```json
{ "request_id": "start_0123456789abcdef" }
```

Extra fields are rejected. Response:

```json
{
  "assignment": { "status": "started", "allowed_actions": ["continue"] },
  "assessment_id": 123,
  "practice_path": "/learner/practice/123"
}
```

The response assignment includes all fields defined by `LearnerAssignmentDetail`.

Start uses a conditional `assigned → started` update, increments assignment version, sets `started_at`, stores the request ID, and appends one `assignment_started` audit event. Same-key and different-key retries after a successful start return the same assessment. Concurrent starts create no second attempt or audit transition.

Overdue alone does not block start. Invalid states return `409`; missing/inconsistent linked content returns `503`; other learners and drafts remain `404`.

## Actions and navigation

| Assignment state | `next_action` / `allowed_actions` | Navigation |
|---|---|---|
| `assigned` | `start` | POST start, then use returned Practice path |
| `started` | `continue` | POST start may be safely replayed or use the returned assessment ID |
| `submitted` | `view_submission` | Existing `/revision/learner/{assessment_id}/submission` |
| `completed` | `view_feedback` | Existing `/revision/learner/{assessment_id}/feedback` |
| `cancelled` | none | Read-only history; assessment ID omitted |

## Errors

| Code | Meaning |
|---|---|
| `401` | Missing, expired, revoked, wrong-audience, inactive, or stale learner session |
| `403` | Authenticated non-learner role |
| `404` | Missing, draft, sibling, or other-family assignment |
| `409` | Invalid lifecycle state or reused action key on another target |
| `422` | Invalid request, filter, limit, due value, status, or cursor |
| `503` | Missing/mismatched persisted assignment content |
