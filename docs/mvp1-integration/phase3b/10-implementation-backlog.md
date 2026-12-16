# Phase 3B controlled implementation backlog

## Sequencing principle

Separate parent assignment management, learner execution, and parent review integration. Each milestone must leave existing self-directed Practice and Phase 2B/2C behavior working.

## Milestone 0 — approval and safeguards

1. Approve this model, lifecycle, due-date policy, cancellation rule, and one-attempt limit.
2. Confirm display timezone policy (`Africa/Nairobi` default with explicit IANA zone).
3. Create and verify a non-overwriting SQLite backup.
4. Capture current quality-gate results and working-tree baseline.
5. Define an injectable clock and normalized idempotency helper conventions.

**Exit gate:** architecture decisions signed off; backup restore verified; no code yet depends on assignments.

## Milestone 1 — shared CBC and generation service

1. Move `CBC_SUBJECTS`/`CBC_STRANDS` and validation into a shared backend domain module.
2. Extract the hardened learner generation validation/persistence orchestration so self-directed Practice and assignment publish share it.
3. Preserve mock AI and rate limits; define parent publish limit semantics.
4. Keep existing routes behavior-compatible.
5. Add service-level regression tests before assignment tables are consumed.

**Risk addressed:** avoids reusing the weaker legacy parent generation route and avoids duplicated curriculum rules.

## Milestone 2 — schema and domain service

1. Add Assignment and AssignmentAuditEvent SQLAlchemy models/relationships.
2. Add the Alembic revision after `20261110_04` with constraints/indexes.
3. Add Pydantic assignment schemas with `extra='forbid'` on mutation inputs.
4. Implement timezone conversion/clock helpers.
5. Implement parent/learner scoped lookup helpers and transition service with versioned compare-and-set.
6. Test migration on a restored SQLite copy and run integrity checks.

**Exit gate:** model/migration/service tests pass; no UI or public workflow required yet.

## Milestone 3 — parent assignment management API

1. Add options, create, list, detail, patch, publish, and cancel routes.
2. Add cursor pagination and server-derived indicators/count queries.
3. Implement publish reservation, safe generation failure, and idempotency matching.
4. Write assignment audit events transactionally.
5. Add ownership, enumeration, stale version, duplicate creation/publish, and cancellation tests.
6. Keep admin routes unchanged.

**Exit gate:** parent can manage drafts/published records entirely through API; learner visibility tests prove drafts are hidden.

## Milestone 4 — parent React management UI

1. Add typed API contracts/client methods and assignment data hooks.
2. Add parent assignment directory, create/edit form, and detail routes/pages.
3. Reuse current parent styles/components without coupling to learner PracticeContext.
4. Add real assignment actions to Parent Dashboard only after the API exists.
5. Add unit tests for filters, error/empty states, versions, idempotency-key stability, and publish retry.
6. Add initial parent Playwright journey and responsive checks.

**Exit gate:** parent creation/management works; learner execution is still safely unavailable until next milestone.

## Milestone 5 — learner visibility and execution

1. Add learner list/detail/start routes.
2. Add reverse assignment guard to existing learner assessment retrieval/submission.
3. Atomically synchronize assignment on submission.
4. Add learner assignment list/detail and dashboard panel.
5. Route start/continue to the existing Question Player with optional assignment context.
6. Add cancellation bypass, sibling isolation, duplicate start, late start/submission, and mobile Playwright coverage.

**Exit gate:** one linked learner can complete one linked assessment; self-directed Practice regression remains green.

## Milestone 6 — parent review and completion integration

1. Link assignment detail to existing assessment review.
2. Atomically set Assignment completed on existing release transition.
3. Show linked assessment sub-status while Assignment remains submitted.
4. Add dashboard submitted/overdue/completed counts derived from real records.
5. Verify feedback and Phase 2C released analytics remain unchanged.
6. Add full parent mark/review/release and learner feedback Playwright journey.

**Exit gate:** end-to-end lifecycle is complete without duplicate marking/scoring logic.

## Milestone 7 — hardening and release

1. Run concurrency tests for publish, start, submit/cancel, and release.
2. Run complete backend, React unit, Playwright, TypeScript/Vite, Docker, migration, integrity, and audit gates.
3. Verify safe logging/no child content in audit metadata.
4. Test backup/upgrade/rollback on a production-like SQLite copy.
5. Update README, screen matrix, API docs, and operational deployment steps with actual results.
6. Review accessibility and 1440/1280/768/390 rendered layouts.

## Suggested file impact (implementation phase only)

Backend additions/edits are expected around:

- `backend/app/models.py`, `schemas.py`, `main.py`, `access.py`
- new assignment domain/service and route modules
- extracted CBC/generation service used by `routes/revision.py`
- targeted assignment synchronization in `routes/assessment_workflow.py`
- one new Alembic revision
- new backend assignment tests plus existing workflow regression tests

Frontend additions/edits are expected around:

- `frontend/src/App.tsx`
- `frontend/src/api/types.ts`, `client.ts`, and tests
- new assignment hooks/components/pages/styles
- small Parent Dashboard, learner dashboard, Practice/Question Player integration points
- new unit and Playwright assignment tests

This list is not authorization to modify code during discovery.

## Deferred backlog

- Multiple attempts/retakes and attempt aggregation policy.
- Server-persisted answer drafts.
- Assignment templates, recurring assignments, bulk learner assignment.
- Email, SMS, WhatsApp, push, background reminders, or scheduler.
- AI recommendations or “assign next” suggestions.
- Admin assignment oversight UI/API.
- Assignment deletion, ownership transfer, or archival policy.
- PostgreSQL migration.

## Delivery risk register

| Risk | Mitigation |
|---|---|
| Duplicate AI generation | Publish reservation + unique request/assessment constraints |
| SQLite write contention | Short transactions, AI outside lock, compare-and-set, existing busy timeout |
| Cancellation bypass | Reverse assignment guard on existing assessment routes |
| Ownership drift | Parent and current Student ownership joined on every parent access |
| Fabricated dashboard claims | Server-derived counts only; honest empty states |
| Curriculum rule divergence | Shared CBC validation service |
| Progress regression | Assessment remains only score source; released-only Phase 2C unchanged |
| Timezone ambiguity | IANA conversion server-side; reject ambiguous/nonexistent input |
| UI stale overwrites | Version field, `409` reload, stale-response guards |
