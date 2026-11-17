# Phase 3B security, ownership, and audit

## Authorization invariants

1. Parent and learner sessions remain separate and retain current audience/token-type checks.
2. Every parent assignment operation uses `require_parent`; every learner assignment operation uses `require_learner`.
3. `parent_id` is always derived from the authenticated parent, never accepted from JSON.
4. Learner identity is always derived from the learner token's validated User/Student linkage; learner APIs accept no `student_id` body/query override.
5. Parent queries require both Assignment parent ownership and current Student ownership.
6. Assignment ID or assessment ID alone never grants access.
7. Learners never receive draft assignments, another sibling's assignment, parent IDs, audit metadata, expected answers, marking guides, or unreleased results.
8. Existing marking/release role and ownership checks remain unchanged.
9. Expired, revoked, wrong-audience, inactive-user, or stale learner credential-version tokens are rejected before resource lookup.

## Query patterns

Parent detail/mutation should use an ownership-concealing joined query equivalent to:

```text
Assignment JOIN Student
WHERE Assignment.id = :id
  AND Assignment.parent_id = :current_parent_id
  AND Student.id = Assignment.student_id
  AND Student.parent_id = :current_parent_id
```

Learner detail/start should use:

```text
Assignment
WHERE Assignment.id = :id
  AND Assignment.student_id = :authenticated_student_id
  AND Assignment.status != 'draft'
```

Return `404` when these queries find no row. Do not first fetch by public ID and then reveal a `403` that confirms existence.

## Cross-parent, sibling, and stale-ownership behavior

- Parent A cannot create for, list, read, update, publish, cancel, or open assignments for Parent B's child.
- Learner A cannot read/start/continue/submit Learner B's assignment, including a sibling under the same parent.
- A parent token cannot call learner start/submit endpoints; a learner token cannot call parent assignment mutations.
- If database ownership changes outside the current APIs, a stale assigning parent loses mutation/read access because the joined current-ownership predicate fails. The new parent does not automatically gain historical assignment ownership because `Assignment.parent_id` still differs. Such a transfer requires a future audited reconciliation policy; it must not be silently reassigned.

## Assessment linkage guards

Existing assessment access checks are necessary but insufficient for linked assignments. Add a service guard that reverse-loads Assignment by unique `assessment_id`:

- no Assignment row: preserve existing self-directed behavior;
- linked active assignment: require assignment learner and publication visibility;
- linked cancelled assignment: reject learner retrieval/submission with `409` safe copy;
- linked draft (invariant violation): reject with `503` and log safely;
- parent marking paths: continue current owned-Student check, with linked assignment shown only as context.

This guard prevents a learner from bypassing assignment cancellation using a remembered `/learner/practice/{assessmentId}` URL.

## Input and data protection

- Normalize title/instructions as plain text; reject or escape markup at render time.
- Enforce bounded lengths in Pydantic and database-compatible columns.
- Validate IANA timezone names server-side; reject ambiguous/nonexistent local times rather than guessing.
- Never log bearer tokens, PINs, assignment instructions containing child data, learner answers, questions, expected answers, or provider responses.
- Apply `Cache-Control: no-store` to authenticated child assignment responses.
- Keep CORS limited to configured origins and add only needed HTTP methods (`GET`, `POST`, `PATCH`, `OPTIONS`; no delete is needed).
- Do not include assignment data in URL query parameters beyond filters/IDs.

## Privilege escalation and enumeration tests

Mandatory negative tests:

- parent creates with another parent's student ID;
- parent lists/filter-queries another parent's student;
- parent reads/patches/publishes/cancels guessed assignment IDs;
- learner reads/starts a sibling or other-family assignment;
- learner sends a forged `student_id` or `parent_id` extra field (schema forbids extras);
- parent uses parent token at learner start/submission;
- learner uses learner token at parent mutation/review;
- direct assessment URL bypass after cancellation;
- draft ID enumeration by learner;
- replay with an idempotency key originally used by another actor/target;
- inactive, expired, revoked, wrong-audience, or old credential-version tokens;
- stale owner after simulated Student ownership change;
- mass-assignment filter/pagination cannot leak rows through counts or cursors.

## Audit events

Assignment audit event types:

- `assignment_created`
- `assignment_edited`
- `assignment_publish_requested`
- `assignment_publish_failed`
- `assignment_published`
- `assignment_started`
- `assignment_submitted`
- `assignment_due_date_extended`
- `assignment_cancelled`
- `assignment_completed`

The existing assessment audit remains authoritative for:

- `assessment_created`
- `answers_submitted`
- marking requested/failed/completed
- marking reviewed
- result released

Do not duplicate assessment scoring/result payloads into assignment audit. Correlation is provided by `assignment_id`, `assessment_id` in safe metadata, actor, request ID, and timestamps.

## Audit write rules

- Audit and state transition commit in the same database transaction.
- Audit is append-only through application code; no update/delete routes.
- Replayed idempotent requests do not append duplicate successful transition events.
- Failed publish can append one bounded failure event per distinct publish attempt; repeated delivery of the same key does not duplicate it.
- Audit metadata records due-date old/new values, changed field names, late flags, and safe failure categories only.
- Server logs may include assignment ID, actor ID, request correlation ID, transition, and exception class; not child content.

## Administration recommendation

MVP 1 requires no new admin assignment route. Existing admin APIs already expose broad assessment data and should not be expanded casually. If read-only support oversight is later approved:

- create a distinct endpoint with explicit admin dependency;
- return minimised metadata, never questions/answers by default;
- require filters and cursor pagination;
- audit every support access;
- document purpose and retention;
- add tests proving no mutation path and no parent/learner role access.

## Security acceptance gate

Phase 3B cannot ship until ownership, cancellation-bypass, unreleased-feedback, token revocation, idempotency cross-actor, and submission/cancellation race tests all pass against isolated databases. Frontend hiding of controls is never accepted as authorization evidence.
