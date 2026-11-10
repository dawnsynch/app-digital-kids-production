# Phase 2C security and data isolation

## Trust boundaries

The existing session/JWT layer validates token audience, database session, revocation, linked learner, and session version (`backend/app/security.py:79-178`). Phase 2C should reuse `require_learner` and `require_parent`; it must not introduce analytics-specific authentication.

Authorization must be applied before loading assessment or interaction data and must remain part of the SQL predicate. Filtering a preloaded collection in application code is not acceptable.

## Role rules

### Learner

- A learner endpoint derives the only permissible learner ID from `current_user.student_id`.
- No learner ID query/path parameter is accepted.
- Only the learner's released assessment aggregates/history and their own approved activity are returned.
- Unreleased answers, scores, feedback, expected answers, marking status, and audit information remain confidential.

### Parent

- A parent can request one learner only if `Student.id == requested_id AND Student.parent_id == current_user.id`.
- Missing and non-owned IDs return identical `404` responses to reduce enumeration.
- A parent summary must never aggregate all siblings unless the endpoint explicitly promises a family aggregate. Proposed Phase 2C endpoints are per learner.
- Selected learner ID must be present in server-side query predicates for assessments and interactions, not only in a prior UI selection.

### Siblings

- Siblings are distinct authorization/data partitions even when they share a parent.
- API caches and frontend query keys include learner ID and role/session.
- Changing the selected child clears old results before rendering the new child's data.

### Admin

Existing admin status does not automatically grant access to learner progress endpoints. MVP 1 has no approved admin analytics requirement. A future admin contract needs a separate route/dependency, documented support purpose, minimum necessary fields, audit event, and tests. Do not bypass parent/learner dependencies for convenience.

## Confidentiality and minimization

- The authoritative filter prevents an unreleased result from affecting a visible count, average, trend, history, or inferred practice recommendation.
- Response objects omit learner full profile, parent identity, submitted answer text, expected answers, raw `result_json`, AI prompt/response data, audit metadata, and request IDs.
- History returns only fields needed to understand released performance; detailed feedback continues through the existing released-feedback authorization path.
- Data-quality counters do not reveal excluded record IDs, topics, scores, or statuses.
- Logs must not record tokens, answers, result JSON, or full API responses. Log route, authenticated user ID/role, learner ID, normalized filters, latency, row count, and error code.

## Error behavior

| Condition | Response | Security behavior |
|---|---|---|
| Missing/expired/revoked session | `401` | No learner existence details. |
| Authenticated wrong role | `403` | Generic role error. |
| Parent requests missing/non-owned learner | `404` | Same body and timing class where practical. |
| Learner tries an ID-bearing parent route | `403` | Ownership query is not attempted as learner. |
| Invalid filter/date/cursor | `422` | Do not echo raw opaque cursor internals. |
| No released data | `200` empty/null contract | Do not return `404` or preview fixtures. |
| Malformed historical row | `200` excluding row, plus safe quality count | Server logs a correlation ID; no raw data leak. |

## Secure caching

- Default MVP response: `Cache-Control: private, no-store` because the data concerns children and is session-scoped.
- If short-lived caching is later proven necessary, cache keys must include authenticated role/user, learner ID, all filters, and a release/version watermark; shared/public caches are prohibited.
- Browser/local storage must not persist progress payloads. Existing auth-storage rules apply.
- Logout/session revocation clears in-memory query caches.

## Integrity and auditability

Analytics endpoints are read-only. They neither update last-viewed fields nor repair data. The assessment audit trail remains the evidence for submission, marking, review, and release. Analytics responses should include a generated request/correlation ID in headers for investigation, not the internal audit payload.

Future corrections must be append-only/versioned and auditable. A corrected score must never overwrite history without actor, reason, old/new version, and a new release decision.

## Required adversarial tests

- Learner cannot change path/query/body to target another learner.
- Parent A receives the same `404` shape for Parent B's learner and a nonexistent learner.
- Parent with two children never receives sibling B data from a sibling A query or cached response.
- Subject/strand/date filters cannot widen scope through empty strings, duplicate parameters, encoded values, or malformed cursors.
- An unreleased high/low score does not alter any visible aggregate or timing-based inference.
- Revoked learner/parent sessions cannot use cached analytics responses.

