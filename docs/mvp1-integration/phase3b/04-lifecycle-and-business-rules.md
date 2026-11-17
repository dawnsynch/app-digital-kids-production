# Phase 3B lifecycle and business rules

## Public assignment states

```text
draft ──publish──> assigned ──learner start──> started ──submit──> submitted ──release──> completed
  │                   │                          │
  └────cancel─────────┴────────cancel────────────┘
                         (only before submission)
```

`overdue` and `late` are derived indicators, not states. Assessment marking states remain on `AssessmentAttempt` and are not copied into the assignment state enum.

## State meanings

| State | Meaning |
|---|---|
| `draft` | Parent configuration exists; no learner-visible activity and no usable linked assessment |
| `assigned` | Question generation succeeded, the assessment is `ready`, and the learner may start |
| `started` | Learner has opened the assignment at least once; linked assessment remains the single attempt |
| `submitted` | Immutable answer snapshot exists; parent marking/review/release may proceed |
| `completed` | Parent has reviewed and released the linked assessment result |
| `cancelled` | Parent stopped the assignment before submission; historical record is retained |

## Transition contract

### Create: none → draft

- **Actor:** authenticated parent.
- **Prerequisites:** owned Student; valid CBC configuration; valid optional due date; unused or matching creation request ID.
- **Validation:** parent ID from token; grade from Student; normalized text; subject/strand relationship; configured count limit.
- **Changes:** insert Assignment version 1, `status=draft`, `created_at=updated_at=now`; insert `assignment_created` audit.
- **Failure:** `404` unowned learner, `422` schema, `400` unsupported CBC combination, `409` reused key with different payload.
- **Concurrency:** unique request ID guarantees one row.

### Edit draft: draft → draft

- **Actor:** owning parent.
- **Prerequisites:** expected version equals stored version.
- **Validation:** all changed fields; current Student still owned; at least one field supplied.
- **Changes:** update allowed fields, increment version, update timestamp; audit changed field names and due-date old/new values.
- **Failure:** `404` concealed ownership, `409` stale version/state.
- **Concurrency:** `UPDATE ... WHERE id=? AND parent_id=? AND status='draft' AND version=?`.

### Publish: draft → assigned

- **Actor:** owning parent.
- **Prerequisites:** expected version; current ownership; learner profile is valid; no linked assessment; publish request key.
- **Validation:** revalidate CBC snapshot and question count; enforce parent/learner generation rate policy; due date may already be near but must be a valid instant.
- **Generation decision:** generate at publish, synchronously, by extracting the existing hardened Practice generation logic into a shared service. Do not call the weaker legacy parent generation route.
- **Changes on success:** create AssessmentAttempt using assignment snapshot; validate complete internal questions; set assessment `ready`; add existing `assessment_created` audit; set unique `assessment_id`; set assignment `assigned`, `published_at`, increment version; add `assignment_published` audit. The final linking/status writes occur in one database transaction after AI returns.
- **Failure:** generation/validation failure removes or leaves no usable `created` assessment, keeps Assignment `draft`, records a safe `assignment_publish_failed` event, and returns `503`. No learner visibility.
- **Concurrency:** publish request uniqueness plus conditional draft/version update; a loser reloads and returns the same assigned result for the same request or `409` otherwise.

AI generation occurs outside a long-held write transaction. A short-lived reserved AssessmentAttempt in `created` may be inserted with the unique publish request before the provider call. On failure it is deleted in the same manner as current learner generation; on crash, a later retry may reclaim a stale `created` reservation only under an explicit timeout rule. Never generate twice merely because the client retries.

### Start: assigned → started

- **Actor:** authenticated learner linked to `student_id`.
- **Prerequisites:** assignment published and not cancelled; linked assessment exists and is `ready`; expected student from token; request ID.
- **Validation:** learner identity derives from token; no client learner ID is trusted.
- **Changes:** set `started_at` once, `status=started`, increment version; audit `assignment_started` with `late_start` derived by server time.
- **Failure:** `404` for another learner/nonexistent ID; `409` for cancelled, submitted, completed, or broken link; `503` for inconsistent content.
- **Concurrency:** conditional `assigned → started`. A concurrent duplicate returns the existing started assignment and same assessment.

### Continue: started → started

- **Actor:** linked learner.
- **Prerequisites:** assessment remains `ready`; assignment not cancelled.
- **Changes:** none; return same assessment ID and safe assignment detail.
- **Limitation:** server-side draft-answer persistence is not introduced. The UI must not promise restoration of unsent answers from another browser session.

### Submit: started/assigned → submitted

- **Actor:** linked learner through the existing assessment submission endpoint.
- **Prerequisites:** linked assessment `ready`; assignment not cancelled; immutable normalized answer set and submission request ID.
- **Validation:** existing question/answer checks plus assignment reverse lookup and learner ownership.
- **Changes:** existing assessment compare-and-set to `submitted`; assignment compare-and-set to `submitted`, `submitted_at=assessment.submitted_at`, version increment; assessment and assignment audit events. These database changes must commit atomically.
- **Failure:** existing `422` answer errors, `409` locked/cancelled/conflicting request, or `404/403` ownership behavior consistent with current endpoint.
- **Concurrency:** cancellation and submission both require the active state and assessment `ready`. One transaction wins. If submit wins, cancel returns `409`; if cancel wins, submit returns `409` before answers are stored.

Defensive support for `assigned → submitted` handles a client that opens the assessment through an already-returned link without a separate start call; the service should record both first-start and submit timestamps in that transaction.

### Mark/review: submitted → submitted

- **Actor:** owning parent through existing Phase 2B routes.
- **Prerequisites and validation:** unchanged assessment workflow.
- **Changes:** only AssessmentAttempt detailed status/audit changes. Assignment remains `submitted`.
- **Failure/retry:** existing `marking_failed` retry behavior remains authoritative.

### Release: submitted → completed

- **Actor:** owning parent through existing release route.
- **Prerequisites:** existing valid reviewed marking result.
- **Changes:** existing assessment `marked → released`; assignment linked by unique assessment ID becomes `completed`, sets `completed_at=released_at`, increments version; both audit events in one transaction.
- **Idempotency:** repeated release returns the same released/completed result without duplicate audit transitions.

### Cancel: draft/assigned/started → cancelled

- **Actor:** owning parent.
- **Prerequisites:** expected version; current ownership; if linked, assessment must still be `ready` and have no submitted answers.
- **Changes:** status/cancel timestamp/actor/request ID/version; audit cancellation and prior status. Linked assessment is retained unchanged for evidence.
- **Access effect:** assignment-aware learner assessment retrieval/submission denies the linked attempt. Parent assignment detail remains readable. The assessment does not appear in the existing parent submission review queue.
- **Failure:** `409` after submission or on stale version; `404` concealed ownership.
- **Concurrency:** conditional assignment state/version plus assessment status check in the same transaction.

## Editing matrix

| Field | Draft | Assigned | Started | Submitted / Completed / Cancelled |
|---|---:|---:|---:|---:|
| Learner | Yes | No | No | No |
| Subject/strand/term/difficulty/count | Yes | No | No | No |
| Title | Yes | Yes | No | No |
| Instructions | Yes | Yes | Yes (clarification only) | No |
| Due date | Yes | Yes | Extension only | No |

“Extension only” means null → future instant or existing due instant → later instant. It cannot shorten the deadline or rewrite historical lateness. Every change is audited.

## Deadline rules

- Server time is authoritative.
- Start and submission after due time are allowed but marked late for MVP 1.
- A submission is on time when `submitted_at <= due_at` (inclusive).
- No due date means never overdue.
- No background job changes status at the deadline.
- Deadline extension never erases the audit event containing the previous deadline. The current derived late indicator uses the current due date; audit/reporting can reconstruct what changed.

## Restart and attempts

- One assignment has one assessment attempt.
- A learner cannot restart after submission.
- Reopening a `ready` attempt is continuation, not a new attempt.
- Retakes and multiple attempts are deferred because they require attempt numbering, aggregation/scoring policy, and parent intent that the current architecture does not define.

## Invariant checks

- `draft` normally has no assessment; `assigned|started|submitted|completed` must have exactly one.
- `assigned|started` linked assessment must be `ready`.
- `submitted` linked assessment is in an existing submitted/review state.
- `completed` linked assessment is `released` and timestamps match.
- `cancelled` cannot link to a submitted/released assessment.
- Parent/Student ownership must still match for every parent mutation.

Any invariant violation returns safe `503` copy, emits a server diagnostic without child content, and must not be “repaired” silently by the client.
