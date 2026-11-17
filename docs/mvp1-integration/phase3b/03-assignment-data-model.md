# Phase 3B assignment data model

## Aggregate boundary

`Assignment` records parent intent, learner target, CBC configuration snapshot, deadline, and lifecycle. `AssessmentAttempt` records generated questions, learner answers, marking, result, and release. The relationship is optional one-to-one while a draft exists and mandatory one-to-one after publication.

`LearningInteraction` is not part of this aggregate.

## Proposed `assignments` table

| Column | Type / nullability | Rule |
|---|---|---|
| `id` | integer PK | Server generated |
| `parent_id` | integer FK `users.id`, not null | Authenticated creator/owner; role must be parent in service validation |
| `student_id` | integer FK `students.id`, not null | Must be currently owned by `parent_id` |
| `assessment_id` | integer FK `assessment_attempts.id`, nullable, unique | Null only for draft/cancelled-before-publish; set exactly once after successful generation |
| `request_id` | string(64), not null, unique | Idempotent creation key; same key cannot create a second row |
| `title` | string(160), not null | Normalized plain text |
| `instructions` | text, nullable | Plain text, maximum 2,000 characters at schema/service layer |
| `grade` | integer, not null | Snapshot from Student at creation, constrained 5–7 |
| `term` | integer, not null | Constrained 1–3 |
| `subject` | string(120), not null | Valid CBC subject for snapshotted grade |
| `strand` | string(200), not null | Valid strand for subject |
| `difficulty` | string(20), not null | `Easy`, `Medium`, or `Hard` |
| `question_count` | integer, not null | Existing supported value and within configured server maximum |
| `status` | string(20), not null | `draft`, `assigned`, `started`, `submitted`, `completed`, `cancelled` |
| `due_at` | timezone-aware datetime, nullable | UTC instant; null means no deadline |
| `version` | integer, not null, default 1 | Increment on every mutation; used in compare-and-set predicates |
| `publish_request_id` | string(64), nullable, unique | Idempotent publish/generation key |
| `start_request_id` | string(64), nullable, unique | Idempotent learner start key |
| `cancel_request_id` | string(64), nullable, unique | Idempotent cancellation key |
| `created_at` | timezone-aware datetime, not null | UTC |
| `updated_at` | timezone-aware datetime, not null | UTC, changed on mutation |
| `published_at` | timezone-aware datetime, nullable | Set with `assigned` |
| `started_at` | timezone-aware datetime, nullable | First successful learner start |
| `submitted_at` | timezone-aware datetime, nullable | Assignment transition time; must correspond to assessment submission |
| `completed_at` | timezone-aware datetime, nullable | Set when linked assessment is released |
| `cancelled_at` | timezone-aware datetime, nullable | Set on cancellation |
| `cancelled_by_user_id` | integer FK `users.id`, nullable | Parent actor for cancellation |

### Why snapshots are stored

Grade and CBC configuration are stored rather than derived from Student because a learner's grade can change and historical assignments must remain auditable. AssessmentAttempt stores the same instructional snapshot because it must remain independently markable. Assignment services must assert equality when linking the attempt.

### Values that are derived

Do not store:

- `is_overdue`: derive from authoritative server time, `due_at`, and active status;
- `is_late_submission`: derive from `submitted_at > due_at`;
- score, percentage, review status, feedback availability: derive from the linked assessment;
- learner name and current grade: join Student for display while retaining the grade snapshot;
- `assigned_count`, `in_progress_count`, or other dashboard metrics: aggregate from rows.

Transition timestamps are intentionally stored. They are audit anchors, support indexed operational queries, and remain meaningful even if assessment details are archived. The transition service must update them consistently with status.

## Proposed `assignment_audit_events` table

| Column | Type | Rule |
|---|---|---|
| `id` | integer PK | Append only |
| `assignment_id` | FK assignments, not null | Indexed |
| `actor_user_id` | FK users, not null | Authenticated actor |
| `actor_role` | string(20), not null | Snapshot of role |
| `event_type` | string(48), not null | Indexed controlled value |
| `previous_status` | string(20), nullable | Null for creation if preferred |
| `new_status` | string(20), not null | Resulting assignment status |
| `version` | integer, not null | Assignment version after change |
| `request_id` | string(64), nullable | Correlation/idempotency evidence |
| `metadata_json` | text, nullable | Bounded, non-secret metadata only |
| `created_at` | timezone-aware datetime, not null | UTC |

Audit metadata may include changed field names, old/new due timestamps, `late_start`, `late_submission`, linked assessment ID, or a safe generation failure category. It must never include tokens, PINs, full questions, answers, expected answers, provider diagnostics, or child free-text responses.

## Relationships

- User(parent) `1 → many` Assignment via `parent_id`.
- Student `1 → many` Assignment via `student_id`.
- Assignment `0..1 ↔ 0..1` AssessmentAttempt via unique `assessment_id`.
- Assignment `1 → many` AssignmentAuditEvent.
- AssessmentAttempt retains its existing Student and AssessmentAuditEvent relationships.

The direct `parent_id` is deliberate even though parent ownership can be reached through Student. It supports fast parent directories and preserves the assigning parent snapshot. Every access/mutation query must still require both `Assignment.parent_id == current_parent.id` and `Student.parent_id == current_parent.id` to detect stale ownership rather than trusting denormalization.

## Constraints and indexes

Database-backed guarantees:

- unique `assignments.request_id`;
- unique nullable `assignments.assessment_id`;
- unique nullable publish/start/cancel request IDs;
- check grade 5–7, term 1–3, question count 1–configured hard maximum where portable, version >= 1;
- check controlled status and difficulty values;
- service-level consistency checks for status/timestamp combinations (SQLite check constraints can supplement but not replace transition logic).

Indexes:

- `(parent_id, status, updated_at DESC, id DESC)` for parent directory;
- `(parent_id, student_id, status, updated_at DESC, id DESC)` for learner-filtered parent views;
- `(student_id, status, due_at, id)` for learner assignment list and overdue queries;
- `(assessment_id)` unique for reverse lookup from assessment workflow;
- `(assignment_id, id)` on audit events;
- `(event_type, created_at)` on audit events only if operational queries justify it after measurement.

Avoid an index for every timestamp in MVP 1. Add only measured query-path indexes.

## Migration strategy

1. Create a verified, non-overwriting SQLite backup using the existing scripts.
2. Add one Alembic revision after `20261110_04` that creates `assignments`, `assignment_audit_events`, foreign keys, unique constraints, and measured indexes.
3. Use SQLite-compatible batch operations/dialect handling consistent with existing migrations.
4. Run migration against a restored copy first; verify `PRAGMA foreign_key_check`, `PRAGMA integrity_check`, row counts, indexes, and downgrade on a disposable copy.
5. Deploy migration before application code that references the tables.
6. Do not rely on startup `create_all()` to upgrade existing databases.

No backfill is required. Existing assessments remain self-directed/legacy and have no Assignment row. Existing `LearningInteraction.assignment_json` remains untouched. Assignment-aware checks apply only when an Assignment row references the assessment.

## Legacy and deletion policy

- Legacy assessments without assignments continue through existing routes and analytics.
- Assignment deletion is not exposed. Cancellation preserves records.
- Student or parent deletion is not currently an application capability. A future deletion design must explicitly choose restrict/archive behavior; do not add cascading assignment deletion in Phase 3B.
- A future learner ownership transfer must either reject while active assignments exist or cancel/archive them under an audited transaction. Current APIs do not expose transfer.
