# Phase 2C architecture decision and GO/NO-GO

## Decision

**Recommendation: CONDITIONAL GO for a small Phase 2C implementation; NO GO for direct dashboard release today.**

The existing Phase 2B assessment projection contains enough reliable scalar data for released-assessment summary, history, subject performance, assessment-level strand performance, deterministic practice areas, and bounded improvement trends. SQLite remains appropriate for MVP 1. A new analytics table, warehouse, event stream, or PostgreSQL migration is not warranted.

The conditions are contract approval, read-only profiling of copied data, measured index/query-plan validation, implementation of role-specific APIs, and the complete security/formula/UI acceptance suite. The current legacy progress endpoints and mock React screens must not be treated as production analytics.

## Architecture decision record

### Context

Phase 2B established immutable submission, validated marking, parent review, explicit release, and audit events. Phase 2C needs learner/parent progress without changing those semantics or introducing new learning features.

### Chosen approach

1. Treat each valid released `AssessmentAttempt` as the analytics fact.
2. Aggregate scalar score/maximum and snapshot dimensions in SQL.
3. Use a macro-average of normalized assessment percentages.
4. Keep completed activity separate from measured academic performance.
5. Use role-specific endpoints: learner identity from session; parent learner ID with ownership predicate.
6. Use cursor pagination and deterministic release-time ordering.
7. Parse result JSON only for question/detail use, not routine aggregates.
8. Keep SQLite; add only an evidence-backed composite index migration.
9. Preserve legacy endpoints during consumer migration.
10. Keep mock/unsupported concepts out of authenticated production displays.

### Rejected now

- Reusing `/progress/student/{id}` as the authoritative contract: it includes unreleased scores, derives stale statuses, loads all rows, and exposes a broad student object.
- Reusing `/progress/summary`: it aggregates siblings and reads unreleased results.
- Treating learning interactions as academic performance: provenance and completion semantics are insufficient.
- Grouping AI `weak_areas` text as CBC taxonomy: it is unnormalized.
- Precomputed analytics tables/materialized views: no demonstrated scale need.
- PostgreSQL migration: explicitly deferred and unnecessary for this slice.
- Parent correction analytics: correction/version history does not exist.

## Readiness summary

### Reusable now

- Released lifecycle and timestamps.
- Learner/parent ownership relationships and secure session dependencies.
- Scalar score and maximum marks.
- Assessment-time grade, term, subject, and topic snapshots.
- Validated question-level awarded/available marks.
- Current released marking version and append-only workflow audit.
- Typed React API client pattern and existing branded/responsive visual components.
- Parent assessment workflows and learner session route guards.

### Missing or requiring enhancement

- Role-aware released-only analytics APIs and explicit response schemas.
- Cursor pagination and query-efficient aggregate service.
- Evidence-backed composite assessment index.
- Normalized CBC taxonomy/question-to-strand relation.
- Immutable correction versions.
- Trustworthy lesson completion, learning duration, streak, achievement, and curriculum-goal models.
- Protected/connected learner Progress route and implemented parent progress screens.
- Historical reconciliation policy for pre-Phase-2B rows.

## Conditions before implementation GO

1. Approve metric definitions, thresholds, minimum samples, and UI terminology.
2. Profile only a copy/test database and document legacy/malformed/free-text cohorts.
3. Approve the learner/parent route contracts and no-admin-by-default policy.
4. Measure query plans and approve the smallest needed SQLite index migration.
5. Agree which current mocks are removed, hidden, or visibly retained as preview-only.
6. Implement and pass `08-testing-and-acceptance-criteria.md` without changing Phase 2B scoring/lifecycle behavior.

## Stop/NO-GO conditions

- Any endpoint exposes or infers another learner's or sibling's data.
- Any unreleased result influences learner-visible analytics.
- Score/result inconsistencies are silently resolved or records are mutated during reads.
- The UI presents unsupported fixture statistics as actual learner progress.
- Migration testing touches, resets, or detaches the active database/volume.
- Implementation requires changing Phase 2B business logic without a separately approved phase.

## Recommended delivery sequence

Contract approval -> copied-data profiling/query plans -> schemas/query service -> minimal measured index -> learner APIs -> parent APIs -> typed React client/mappers -> learner Progress integration -> parent Progress implementation -> full regression/security/performance validation -> staged release.

This sequence isolates correctness and privacy before UI exposure and avoids speculative infrastructure.

## Final recommendation

Proceed to an implementation-planning review under **CONDITIONAL GO**. Do not release current progress screens as real analytics and do not begin unrelated feature development. Once the six conditions above and the acceptance suite pass, the implementation can move to GO without a database-platform change.

