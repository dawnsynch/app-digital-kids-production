# Phase 2C testing and acceptance criteria

## Current baseline

Phase 2B reports the following verified baseline: 27 backend tests passed; 13 React unit tests passed; 138 Playwright tests passed with 2 intentional skips; TypeScript/Vite production build passed; Docker builds passed; fresh and copied SQLite migrations passed; npm audit reported 0 critical, 0 high, and 2 moderate findings.

Phase 2C changes documentation only. No active database or application behavior was exercised or modified during this discovery. The implementation phase must rerun the baseline and classify any failure as pre-existing (reproducible on the Phase 2B commit) or regression (introduced by the implementation diff).

## Backend unit tests

### Formula fixtures

- No assessments: count `0`, average `null`, empty groups/history.
- One released `0/10`: included, average `0.00`.
- Released `1/2` and `9/10`: macro-average `70.00`, not pooled `83.33`.
- Partial-credit question: classified `partial_credit`; aggregate uses awarded marks exactly.
- `total_marks` zero/negative/null: excluded and counted as invalid marks.
- Score null: excluded.
- Rounding: retain internal precision and round only the returned percentage to two decimals.
- Threshold boundaries: `80` strong, `70` developing, below `70` needs practice, only with sample >= 3.
- Improvement: four comparable results produce correct earlier/later windows; fewer than four returns insufficient data; ±2 points is stable.

### Cohort and lifecycle

For otherwise identical attempts in `ready`, `submitted`, `marking`, `marking_failed`, `needs_review`, `marked`, and `released`, only the released valid row contributes. A scored marked-but-unreleased row and its weak-area JSON must not affect output. A released row missing `released_at` is excluded/classified.

### Query/service tests

- Subject, strand, grade, term, and half-open release-date filters combine with learner scope using AND semantics.
- History ordering is stable when release timestamps tie.
- Cursor pages contain no duplicates or omissions; malformed/foreign cursors return `422`.
- Free-text group labels are handled according to the approved canonicalization rule.
- Malformed result JSON does not crash aggregate routes; detail validation reports a safe data-quality condition.
- Query count is bounded and independent of number of assessments/groups; no per-row learner/interaction lookup.

## Backend authorization and privacy tests

- Unauthenticated, expired, revoked, wrong-audience, and session-version-invalid tokens receive `401`.
- Parent token on learner route and learner token on parent route receive `403`.
- Learner route cannot accept or override `student_id` through query/path/header/body.
- Parent A sees only Parent A's requested learner.
- Parent A receives the same `404` body for Parent B's learner and an absent learner.
- Parent with siblings A/B receives no B values, labels, timestamps, counts, or cache result in A's responses.
- Unreleased score changes do not change learner-visible response bodies or ETags/cache entries.
- Response schemas contain no raw answer, expected answer, result JSON, request ID, parent identity, or audit metadata.
- Admin token is rejected unless a separately approved admin contract exists.

## API contract tests

- OpenAPI exposes explicit response models and documented filters/errors.
- Summary returns `null`, not `0`, for unavailable averages/latest values.
- Datetimes serialize with UTC offsets; naive date inputs are rejected.
- Limits enforce default and maximum; negative/oversized values return `422`.
- Activity union discriminators match their fields; interaction items never carry academic percentages.
- Data-quality counters are non-negative and do not expose excluded IDs.
- Secure response cache headers follow the policy.

## React unit/integration tests

- Typed client constructs each learner/parent URL and serializes filters once.
- Learner client methods contain no student ID parameter.
- Mappers format percentages/nulls, sample classifications, and Nairobi-local dates correctly.
- Progress summary renders released-assessment count and average from API values.
- Subject/strand cards show sample count and `insufficient_data` rather than a fabricated score.
- Loading, empty, insufficient-data, network error, `401`, `403/404`, retry, and partial-data states are accessible.
- Rapid filter/learner switching ignores or cancels stale responses.
- Logout and learner switch clear cached payloads.
- No authenticated analytics component imports `PROGRESS_METRICS`, `SUBJECT_PROGRESS`, or `RECENT_LEARNING` fixtures.
- Unsupported learning time, term completion, streak, achievements, and lesson totals are hidden or explicitly preview-only.

## End-to-end scenarios

1. Learner completes/submits practice; before parent release, learner summary/history are unchanged.
2. Parent marks and reviews; before release, learner analytics remain unchanged.
3. Parent releases; the learner sees exactly one new history item and recalculated aggregates after refresh.
4. Zero-score released assessment is visible and lowers average correctly.
5. Marking failure/retry produces one released assessment fact, not duplicates.
6. Parent selects sibling A then B; the UI clears A and renders only B.
7. Cross-parent URL manipulation yields the same not-found UI as an absent learner.
8. History pagination through tied timestamps returns every assessment exactly once.
9. Mobile, tablet, and desktop layouts preserve current branding, focus order, readable charts, and empty/error states.
10. Session revocation prevents subsequent requests and no stale cached progress is rendered as current.

## Performance and migration tests

- Capture `EXPLAIN QUERY PLAN` before/after any proposed index on representative copied data.
- Establish an agreed test volume (recommended initial fixture: 10,000 attempts across 500 learners) and latency budget in CI/local benchmark; do not claim a production SLA from local measurements.
- Summary/group/history queries remain bounded and paginated; memory use does not scale with the full learner history for a page request.
- Fresh SQLite upgrade, copied SQLite upgrade, downgrade rehearsal where supported, Docker volume reuse, and application startup pass.
- The active database is never used for destructive migration testing.

## Release acceptance criteria

Implementation is a GO only when:

- every metric matches the approved formulas and released-only cohort;
- all role/ownership/sibling/unreleased-confidentiality tests pass;
- history/activity are cursor paginated and query counts are bounded;
- copied-database migration/query-plan evidence is recorded;
- no authenticated analytics screen presents mock data as real;
- full Phase 2B regression suites/builds/Docker checks pass, or each baseline-only failure is reproduced and documented;
- no critical/high dependency vulnerability is introduced;
- product, assessment, security, backend, frontend, and QA owners approve the contract and evidence.

Any confidentiality/ownership failure, incorrect released-only filtering, destructive database behavior, or silent score inconsistency is an automatic NO GO.

