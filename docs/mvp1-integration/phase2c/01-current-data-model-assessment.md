# Phase 2C current data-model assessment

## Scope and evidence

This is a read-only assessment of the Phase 2B baseline (`6b6813e`). No database, migration, API, or UI change is part of Phase 2C discovery. The baseline reports are `../phase2a-cbc-practice.md` and `../phase2b-answer-submission-marking.md`.

The worktree was clean at the start of Phase 2C. At completion, the only repository changes are the new untracked documentation files under `docs/mvp1-integration/phase2c/`; no source, migration, configuration, database, or existing report was modified. Local history identifies Phase 2A as `d88f2d7` and Phase 2B as `6b6813e`. This review makes no claim about unavailable remote branches, pull requests, or repository-host metadata.

The principal evidence is:

- `backend/app/models.py:11-28` — learner ownership and current learner grade.
- `backend/app/models.py:86-119` — assessment snapshot, answers, result, lifecycle, and timestamps.
- `backend/app/models.py:122-136` — append-only assessment audit events.
- `backend/app/models.py:139-157` — general learning interactions.
- `backend/app/routes/assessment_workflow.py:138-170` — persisted result validation.
- `backend/app/routes/assessment_workflow.py:173-222` — immutable/idempotent submission transition.
- `backend/app/routes/assessment_workflow.py:329-429` — marking, review, and release transitions.
- `backend/app/routes/progress.py:15-115` — legacy progress calculations.
- `backend/app/schemas.py:153-160,325-344,432-452` — question, result, and legacy progress contracts.

## Authoritative record and lifecycle

`AssessmentAttempt` is the smallest viable analytics fact. It snapshots `student_id`, `grade`, `term`, `subject`, `topic`, and `difficulty`, and stores `score`, `total_marks`, lifecycle status, and workflow timestamps. The learner is linked to one parent by `Student.parent_id`.

The Phase 2B lifecycle is:

`ready -> submitted -> marking -> needs_review -> marked -> released`

A failed marking attempt uses `marking -> marking_failed -> marking`. Learner-visible academic analytics must use only a successfully released result. The authoritative cohort is therefore:

```text
status = "released"
AND released_at IS NOT NULL
AND score IS NOT NULL
AND total_marks > 0
AND result_json is structurally valid and consistent with score/total_marks
```

Generated, submitted, marking, marking-failed, review, and marked-but-unreleased records may describe workflow activity, but must not contribute to learner-visible performance.

## Data availability matrix

| Requested datum | Classification | Exact source | Notes |
|---|---|---|---|
| Assessment score | Available now | `assessment_attempts.score` | Authoritative only for the released cohort. |
| Maximum score | Available now | `assessment_attempts.total_marks` | Must be positive for percentage metrics. |
| Score percentage | Available with calculation | `score / total_marks * 100` | Return `null` when unavailable; never coerce to zero. |
| Subject | Available now | `assessment_attempts.subject` | Free text; normalize only for comparison, without rewriting records. |
| Grade | Available now | `assessment_attempts.grade` | This is the attempt-time snapshot; prefer it over the learner's current grade. |
| Term | Available now | `assessment_attempts.term` | Attempt-time snapshot. |
| CBC strand | Available now at assessment level | `assessment_attempts.topic` | The current UI calls the request field “topic”; Phase 2A uses it as the assessment strand/topic. It is not a normalized CBC taxonomy ID. |
| Question-level marks | Available now | `result_json.marked_questions[*].marks_awarded` and `.total_marks` | JSON validation enforces question identity and total consistency. |
| Correct/incorrect answers | Available with calculation, with caveat | Question-level awarded and available marks | Use `full_credit`, `partial_credit`, `zero_credit`; binary “correct” loses partial-credit meaning. |
| Submission time | Available now | `submitted_at` | UTC storage/serialization policy must be enforced in the contract. |
| Marking time | Available now | `marking_started_at`, `marking_completed_at` | Failed attempts also have workflow/audit evidence. |
| Release time | Available now | `released_at` | The canonical analytics event time. |
| Parent corrections | Not supportable | No correction entity or immutable result-version history | Review/release exists; correction does not. |
| Assessment status | Available now | `status` | Use the Phase 2B state, not JSON presence. |
| Learner ownership | Available now | `AssessmentAttempt.student_id -> Student.id -> Student.parent_id` | Every parent query must include this ownership predicate. |
| Released marking version | Available now for the current result only | `marking_version`; audit event `version` | There is no historical result payload per version. |
| Question-level CBC strand | Requires data-model enhancement | No normalized question-to-strand field | `skill_tested` exists in question/result JSON, but is neither a strand ID nor guaranteed taxonomy value. |
| Learning duration | Not supportable | No duration/start-stop data | Do not infer it from timestamps. |
| Lessons completed | Not reliably supportable | `LearningInteraction.status` is mutable/client-created | Can be reported as interaction activity, not equivalent to assessed performance. |

## JSON integrity and historical limits

The validated Phase 2B result contains question identity, original question/expected answer, awarded/available marks, feedback, aggregate score, percentage, weak areas, strengths, and recommendations. Validation in `assessment_workflow.py:138-170` prevents omitted/extra question IDs, altered submitted answers, out-of-range marks, and inconsistent totals.

Limits remain:

- SQLite cannot efficiently aggregate arbitrary question JSON with the same portability and predictability as scalar columns.
- `weak_areas` and `strengths` are AI-generated text, not normalized taxonomy keys; they must not be used as stable grouping dimensions.
- An assessment has one `topic`; independent per-question strand attribution is unavailable.
- Imported or pre-Phase-2B scored rows without a valid released lifecycle are non-authoritative until an explicit reconciliation process is approved.
- Marking retries update the current result; the audit trail proves transitions and request IDs, but does not retain every historical result body.

## Existing progress APIs are legacy, not Phase 2C contracts

`GET /progress/student/{student_id}` currently loads every attempt and interaction without pagination (`progress.py:50-65`), treats every scored attempt as completed regardless of release (`:56-59`), derives status from JSON presence rather than the lifecycle (`:15-40`), and exposes the full `Student` object. `GET /progress/summary` aggregates siblings together and reads unreleased result JSON (`:76-115`).

These endpoints can remain for compatibility during implementation, but they must not back the new learner-visible analytics UI. Phase 2C should introduce explicit role-aware contracts, then deprecate the old contracts after consumers are migrated.

## SQLite query and index assessment

SQLite is sufficient for MVP 1 if aggregation stays on scalar assessment columns, result JSON is parsed only when question detail is requested, and result sets are paginated. No analytics store, event stream, or PostgreSQL migration is justified.

The main gap is indexing: `AssessmentAttempt.student_id` is not independently indexed, and the current migration only adds lifecycle/request/audit indexes. An implementation migration should be considered—after measuring `EXPLAIN QUERY PLAN`—for:

1. `(student_id, status, released_at, id)` for the authoritative cohort, range filters, and cursor pagination.
2. Optionally `(student_id, status, subject, released_at)` and `(student_id, status, topic, released_at)` if measured group/filter queries need them.
3. Optionally `(student_id, created_at, id)` for learning activity if interaction history is included.

No index or migration is created during discovery.

