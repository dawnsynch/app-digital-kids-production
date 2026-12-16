# Phase 3B existing assignment capability assessment

## Scope and evidence baseline

This assessment was performed against commit `7275ea3` (`feat: integrate Phase 3A parent dashboard`) with a clean worktree at the start of discovery. It is a design artifact only: no application code, migration, or database was changed.

Evidence inspected:

- `backend/app/models.py`, `schemas.py`, `access.py`, `security.py`
- `backend/app/routes/revision.py`, `assessment_workflow.py`, `learning_interactions.py`, `parent_dashboard.py`, `students.py`, `learner_auth.py`, and `admin.py`
- Alembic revisions `20261109_01` through `20261110_04`
- Phase 2A, 2B, 2C, and 3A tests and integration documents
- React routes, API client/types, learner Practice and Question Player, parent dashboard and assessment review pages
- Streamlit MVP 1 interaction tracking and the parent `Digital Kids Assignments Dashboard.png` reference

The baseline pass counts in the Phase 3B request are treated as reported baseline evidence; this discovery did not rerun or claim new test results.

## Capability inventory

| Capability | Existing evidence | Reuse decision |
|---|---|---|
| Parent authentication | Parent JWT, `require_parent`, active-user checks | Reuse unchanged |
| Learner authentication | PIN handoff, server-side `LearnerSession`, revocation/version checks, `require_learner` | Reuse unchanged |
| Learner ownership | `Student.parent_id`, `ensure_student_access`, parent-owned query joins | Reuse pattern; assignment queries must also bind parent and current student ownership |
| CBC configuration | `CBC_SUBJECTS` and `CBC_STRANDS` in `routes/revision.py`; grades 5–7, terms 1–3, Easy/Medium/Hard, 5 or 10 learner questions | Extract to a shared domain service before assignment implementation; do not duplicate constants |
| Question generation | `generate_revision_questions`, mock AI, safe structure validation in learner generation | Reuse service and the hardened validation path |
| Assessment persistence | `AssessmentAttempt` snapshots grade, term, subject, topic, difficulty, count and questions | Reuse as the single assignment attempt |
| Learner question delivery | Safe serialization strips expected answers and marking guides | Reuse `/revision/learner/{assessment_id}` after assignment-aware access guards are added |
| Submission | Idempotent, immutable answer snapshot; compare-and-set from `ready` to `submitted` | Reuse unchanged, adding linked-assignment cancellation/deadline checks |
| Parent marking/review/release | `submitted → marking → needs_review → marked → released`, retry and audit support | Reuse unchanged |
| Feedback | Learner access only after `released` | Reuse unchanged |
| Progress analytics | Only released assessments contribute to Phase 2C formulas | Reuse unchanged; never add separate assignment scores |
| Parent dashboard | Authenticated, learner-scoped composition endpoint and review queue | Extend with assignment-derived counts in a later implementation milestone |
| Parent assessment UI | Submitted-assessment directory and detail/action flow | Link from assignment detail; do not duplicate review UI |
| Learner Practice UI | Setup, generation, Question Player, submission receipt and released feedback | Reuse Question Player; add assignment entry routes that bypass self-selected setup |
| Audit | `AssessmentAuditEvent` captures assessment lifecycle | Reuse for assessment events; add a separate assignment audit table for pre-assessment and assignment-specific transitions |
| Admin | Existing broad read-only assessment/interactions reports | No new assignment oversight endpoint for MVP 1 |

## What exists that looks like assignment functionality

`LearningInteraction.assignment_json` is legacy metadata used by Streamlit-generated Coding/AI, Spiritual Guide, and Hobbies activities. The legacy UI records configuration such as grade, topic/theme/category, materials, or lesson minutes and labels it “Assignment.” The row has only `generated`, `assigned`, `completed`, and `reviewed` free-form status values.

This is not CBC Practice assignment management:

- the JSON has no typed schema, due date, version, publish/start/submit/cancel timestamps, or assessment foreign key;
- it has no uniqueness guarantee for one assessment attempt;
- it cannot efficiently filter or index lifecycle fields;
- both a linked learner and parent can currently patch `learner_response`, `status`, and `assignment_json` through the same endpoint;
- `user_id` means creator, not durable parent ownership, and learner reads are based on `student_id`;
- it has no transition compare-and-set or idempotency keys;
- it belongs to different learning modules and cannot safely inherit CBC scoring and release semantics.

The Streamlit data can remain as legacy learning interaction history. It must not be migrated into Phase 3B assignments automatically.

## Assessment lifecycle already available

The current Practice engine creates an `AssessmentAttempt` in `created`, validates generated content, and moves it to `ready`. A learner can submit once; the server records immutable normalized answers and advances through:

`ready → submitted → marking → needs_review → marked → released`

Failure/retry states include `marking_failed`. Generation failure deletes the incomplete `created` row. Submission, marking request IDs, status predicates, and audit events already cover important idempotency and race cases. Parent queries conceal cross-family assessments with a `404`; learner access is scoped to the authenticated learner's `student_id`.

## Gaps that Phase 3B must add

- A durable parent-created assignment aggregate and audit trail.
- Draft/publish/cancel/start lifecycle and one-assessment-per-assignment guarantee.
- Parent-owned and learner-owned assignment list/detail contracts with cursor pagination.
- Typed due dates, timezone conversion rules, and derived overdue/late indicators.
- Assignment-level idempotency and optimistic concurrency.
- Assignment-aware guards around existing learner assessment retrieval and submission.
- Parent directory/create/detail UI and learner assigned-activity list/detail UI.
- Dashboard indicators derived from real assignment and assessment state.

## Decision: dedicated Assignment model

Use a dedicated `Assignment` model. Do not extend `LearningInteraction` for CBC assignments.

The dedicated model is justified by security boundaries, relational integrity, typed lifecycle fields, query/index requirements, auditability, and concurrency guarantees. It should link one-to-one to an existing `AssessmentAttempt` after successful publication. `AssessmentAttempt` remains the source of truth for questions, answers, marking, result, and release; `Assignment` remains the source of truth for parent intent, learner targeting, deadline, and assignment lifecycle.

## Notable implementation risks discovered

1. Parent `POST /revision/generate` does not apply the learner generation path's CBC subject/strand validation, request idempotency, or full generated-question structure validation. Phase 3B publish must call a shared hardened generation service, not this legacy route directly.
2. Current learner assessment endpoints know only `student_id`. When an assessment is linked to an assignment, they must also reject a cancelled assignment and conceal assignments that are not published to that learner.
3. SQLite `DateTime(timezone=True)` values can be returned without timezone information. Existing code already normalizes such values; assignment services need the same explicit UTC normalization.
4. `Base.metadata.create_all()` runs at startup, but production also runs Alembic. Phase 3B must use a reviewed Alembic migration and verified backup/restore procedure; `create_all()` is not a migration strategy.
5. The assignment design reference contains counts, scores, recommendations, and notification badges that are not currently backed by assignment data. They are visual references only and must not become fabricated UI values.

## Reuse / extend / implement summary

- **Reuse:** authentication, ownership dependencies, CBC generation provider/mock, assessment attempt, Question Player, submission, marking, release, feedback, progress formulas.
- **Extend:** shared CBC validation, assessment access checks, parent dashboard composition, API types/client, route map, and existing test fixtures.
- **Implement:** Assignment and AssignmentAuditEvent tables, assignment services/routes/schemas, assignment React journeys, and assignment-specific tests.
