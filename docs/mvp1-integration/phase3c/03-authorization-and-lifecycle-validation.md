# Phase 3C-1 authorization and lifecycle validation

## Authentication boundary

All three endpoints depend on `require_learner`. The existing security chain validates signature, expiry, `learner_access` token type, `digital-kids-learner` audience, active User, enabled learner access, server-side `LearnerSession`, revocation, session expiry, token ID, student binding, and credential version.

Parent account tokens reach the authenticated boundary but receive `403`. Missing or invalid credentials receive `401`.

## Ownership boundary

Learner assignment queries constrain `Assignment.student_id` to `User.student_id` obtained from the validated token. No client learner identifier is accepted. Detail/start queries also require learner-visible published state. Sibling and cross-family identifiers therefore receive the same `404` as absent records.

Linked assessment access now validates that Assignment and AssessmentAttempt agree on:

- learner/student;
- grade and term;
- subject and strand/topic;
- difficulty and question count;
- lifecycle-compatible assessment status.

A mismatch returns safe `503` to the owning learner and remains concealed from other learners.

## Learner visibility

- `draft`: hidden.
- `assigned`, `started`, `submitted`, `completed`: visible when published and linked consistently.
- `cancelled`: visible only when it was previously published; read-only with no assessment navigation.
- cancelled draft: hidden because it has no publication timestamp.

## Start transition

The start transaction performs a conditional update over assignment ID, token-derived student ID, `assigned` state, current version, and empty start reservation. The transaction sets `started`, start request ID/time, updated time, and `version + 1`, then writes `assignment_started` in the same commit.

Concurrent losers reload the committed row. If it is already started, they receive the same linked assessment. They do not write a second event. Global request-key uniqueness prevents cross-target replay.

Late start is permitted and audited with a server-derived `late_start` boolean. No external provider or AI call occurs in the transaction.

## Data minimisation

Learner assignment schemas omit parent IDs, student IDs/names, assignment audit, answer keys, marking guides, internal questions, answers, scores, unreleased result data, parent notes, review routes, prompts, and provider diagnostics.
