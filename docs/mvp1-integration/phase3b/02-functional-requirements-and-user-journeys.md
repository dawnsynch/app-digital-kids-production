# Phase 3B functional requirements and user journeys

## Product boundary

Phase 3B adds parent-managed CBC Practice assignments. It does not add a new question engine, marking engine, scoring formula, recommendation engine, notification service, or learning module.

MVP 1 supports exactly one learner and one assessment attempt per assignment.

## Roles and capabilities

### Parent

An authenticated parent can:

- create a draft only for a currently owned learner;
- choose term, CBC subject, strand/topic, difficulty, and question count valid for the learner's snapshotted grade;
- enter a title, optional instructions, and optional due date/time;
- save and edit a draft;
- publish a draft, which generates and links the single assessment;
- list and filter their own assignments across owned learners;
- open assignment detail, linked assessment status, and existing parent review screens;
- extend an eligible due date;
- cancel an eligible draft, assigned, or started assignment;
- see real counts derived from assignment rows and linked assessment states.

A parent cannot:

- assign work to an unowned learner;
- change CBC configuration after publication;
- alter submitted answers or released results;
- reopen, clone, or restart the same assignment attempt in MVP 1;
- delete an assignment and its audit history.

### Learner

An authenticated learner can:

- list only their own published assignments;
- view title, instructions, CBC configuration, due date, status, and overdue/late indicators;
- start an assigned activity once;
- reopen the linked assessment while it remains `ready`;
- submit through the existing Phase 2B endpoint;
- see submitted/awaiting-review/completed/cancelled state;
- open released feedback through the existing feedback API.

The current Practice client stores draft answers only in the active browser session. “Continue” means reopening the same server-side assessment; cross-session draft restoration is not promised until server-side draft persistence is separately designed.

### Administration

No assignment-specific administration endpoint or UI is required for MVP 1. Existing administrators must not receive an unrestricted new child-record browsing surface merely because assignments exist. Operational support should use database/audit investigation under existing controlled procedures. A future read-only oversight endpoint requires a separate permission, minimised fields, pagination, access logging, and an approved support use case.

## Functional requirements

### Creation and editing

1. The server derives `parent_id` from the parent token; clients cannot submit it.
2. `student_id` must resolve to a learner currently owned by that parent or return a concealed `404`.
3. Grade is derived from the Student record and snapshotted on the assignment.
4. Subject and strand must be valid for the snapshotted grade; term is 1–3; difficulty is Easy/Medium/Hard; count uses the existing supported values and server maximum.
5. Title defaults from subject and strand when omitted by the initial UI, but the persisted response always contains the final title.
6. Instructions are optional plain text with a bounded length; no HTML is accepted.
7. Due date is optional and must follow the timezone contract.
8. Create is idempotent by `request_id`; the same key plus identical payload returns the same draft, while a different payload returns `409`.
9. Full draft fields are editable using optimistic concurrency.

### Publishing

1. Only a valid draft can be published.
2. Publish revalidates ownership and CBC configuration against the assignment snapshot and current supported curriculum.
3. Publish synchronously generates the single assessment using the existing mock/OpenAI service and hardened structure validation.
4. The learner does not see the assignment until generation succeeds and the assignment reaches `assigned`.
5. Generation failure leaves the assignment in `draft`, leaves no usable assessment, records a safe audit failure event, and returns `503` with retryable copy.
6. Repeated publish with the same request ID is idempotent. A published assignment is returned without generating a second assessment.

### Starting and continuing

1. Only the linked learner can start.
2. Start is a compare-and-set `assigned → started`; repeated requests return the same linked assessment.
3. Start after cancellation returns `409`; an unowned assignment is concealed with `404`.
4. Starting after the deadline is allowed in MVP 1, but the response exposes `is_overdue=true` and the audit event records `late_start=true`.
5. The learner opens the existing Question Player using the returned `assessment_id`.

### Submission, review, and completion

1. Submission uses the existing immutable Phase 2B workflow.
2. Submission after a due date is allowed and labelled late; due dates do not silently discard child work.
3. Successful submission advances the assignment from `started` (or `assigned` for defensive compatibility) to `submitted` in the same service boundary as the assessment submission.
4. Existing parent marking, review, and release permissions do not change.
5. Result release advances the assignment to `completed`. Until release, its status remains `submitted` while the linked assessment exposes its detailed review state.
6. Scores and feedback are read from the assessment/result APIs and are never copied into the assignment.

### Cancellation and edits after publication

- `draft`: all fields editable; cancellation allowed.
- `assigned`: title, instructions, and due date may be edited; CBC configuration is immutable because questions exist; cancellation allowed while the assessment is still `ready`.
- `started`: instructions may be clarified and due date may only be extended; cancellation is allowed only while the linked assessment remains `ready`.
- `submitted`, `completed`, `cancelled`: immutable except for append-only audit data.
- Cancellation never deletes the linked assessment. Assignment-aware assessment guards prevent later retrieval or submission. Historical audit and generated content remain available to authorised parent support paths.

## Parent user journeys

### Journey A: create and publish

1. Parent opens `/parent/assignments` and selects “Create assignment.”
2. Parent selects one owned learner.
3. UI loads server-provided CBC options for that learner.
4. Parent chooses configuration, title/instructions, and optional due date.
5. Parent saves draft. The UI stores returned ID and version.
6. Parent reviews and publishes.
7. While generation runs, publish is disabled only as a convenience; server idempotency remains authoritative.
8. Success opens assignment detail showing `Assigned` and the linked assessment. Failure keeps the draft editable and offers a safe retry.

### Journey B: manage directory

1. Parent filters by learner, status, subject, due window, or overdue indicator.
2. Cursor pagination preserves a stable `(updated_at, id)` order.
3. Parent opens a row to edit an eligible assignment, cancel it, or open the linked review screen.
4. Counts are computed from real rows, not hardcoded reference values.

### Journey C: review submitted work

1. Assignment detail shows `Submitted` plus the linked assessment's review status.
2. Parent follows “Review assessment” to `/parent/assessments/{assessment_id}`.
3. Existing mark, review, and release actions run unchanged.
4. On release, the assignment detail and dashboard show `Completed`.

## Learner user journeys

### Journey D: discover and start

1. Learner dashboard shows a real “Assigned activities” indicator when the API returns items.
2. Learner opens `/learner/assignments` and an assignment detail.
3. Learner sees configuration, parent instructions, due date in the display timezone, and overdue status.
4. “Start assignment” calls the idempotent start endpoint and routes to `/learner/practice/{assessment_id}`.

### Journey E: continue and submit

1. A started assignment returns “Continue practice” and the same assessment ID.
2. The Question Player uses the current session drafts and existing submit confirmation.
3. Submission receipt says the work awaits parent review.
4. Assignment list shows `Submitted`; after release it shows `Completed` and links to released feedback.

### Journey F: cancelled assignment

1. A cancelled assignment remains visible as read-only history.
2. Start/continue controls are absent.
3. A stale direct practice URL is rejected by the backend; the UI returns to assignment detail with clear cancelled copy.

## In-app indicators

No notification table or background scheduler is needed. Derive:

- **New assignment available:** `status=assigned` and `started_at is null`.
- **Overdue:** `due_at is not null`, server `now > due_at`, and status is `assigned` or `started`.
- **Submitted awaiting review:** assignment `submitted` and linked assessment not `released`.
- **Reviewed feedback available:** assignment `completed` and linked assessment `released`.

Counts must come from the same filtered query as the visible data or a dedicated aggregate query. Do not use the design reference's sample badge counts.
