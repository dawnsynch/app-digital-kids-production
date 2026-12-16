# Phase 3C-1 implementation summary

Date: 20 November 2026
Branch: `main`
Git baseline: `3f81635a15212496c000053fbb6e5d993679222b`

## Outcome

Phase 3C-1 implements the secure learner assignment backend without adding a migration or changing question generation, answer storage, marking, scoring, feedback, analytics, or React learner screens.

An authenticated learner can now:

- list only their own published assignment history with bounded cursor pagination;
- filter by lifecycle status, subject, and due category;
- read learner-safe assignment detail;
- start an eligible assigned activity atomically;
- safely replay start/continue and receive the same linked assessment and Practice path;
- observe submitted/completed, overdue/late, and feedback-availability indicators derived from authoritative assignment/assessment state.

## Implementation

- Added dedicated learner assignment response/request schemas.
- Added `backend/app/routes/learner_assignments.py` and registered it with FastAPI.
- Reused existing `Assignment.start_request_id`, `started_at`, `version`, assignment audit, and unique assessment relationship.
- Added shared assignment/assessment invariant validation used by learner assignment and linked assessment access.
- Kept parent drafts hidden. Published cancellations remain safe read-only history; cancelled drafts remain hidden and cancelled assessment navigation is omitted.
- Preserved direct cancellation guards on existing assessment retrieval and submission.
- Fixed an inherited nondeterministic JWT-tampering regression test by mutating a significant Base64URL signature character.

## No schema change

The existing `20261113_05` migration already supplies every field and constraint needed for Phase 3C-1. No Alembic file was added, and no migration was run against the active database.

## Deferred

- Phase 3C-2 React learner assignment list/detail/dashboard screens.
- Phase 3C-3 end-to-end parent-publish through learner-feedback browser workflow.
- Server-side persistence of unsent answers, retakes, notifications, reminders, and PostgreSQL.

Unsent Practice answers remain browser-session memory only.
