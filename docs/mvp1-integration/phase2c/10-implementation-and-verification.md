# Phase 2C implementation and verification

## Implementation summary

Phase 2C implements released-assessment analytics without changing Phase 2B submission, marking, review, release, or feedback behavior. A centralized backend service validates result structure/totals, calculates macro-average percentages, groups by subject and assessment-level strand/topic, produces bounded trends, and provides stable cursor pagination.

Learner APIs derive learner identity from the verified learner session. Parent APIs require one learner ID and resolve it with the parent ownership predicate. React renders real analytics on the authenticated learner Dashboard, protected Progress page, and parent Progress page.

## Final metric definitions

- Eligible: `status=released`, `released_at` present, positive maximum marks, scalar score present, validated result JSON, and consistent question/scalar totals.
- Percentage: `score / total_marks * 100`, rounded to two decimals at response boundaries.
- Average: arithmetic mean of assessment percentages, not pooled raw marks.
- Zero score with positive maximum: included. Zero/negative/missing maximum: excluded as invalid marks.
- Subject/topic classification: fewer than 3 results `insufficient_data`; otherwise `strong >=80`, `developing >=70`, `needs_practice <70`.
- Trend: most recent even window up to 10 comparable results; minimum 4; ±2 percentage points is stable.
- `released_at` is the analytics event time; API timestamps are UTC and React displays `Africa/Nairobi` dates.

## API implementation

Implemented learner and parent summary, assessments, subjects, strands, trend and released-assessment activity routes documented in `04-progress-api-contracts.md`. History/activity default to 20 server-side items (React requests 10) with maximum 100 and opaque `(released_at,id)` cursors. Filters cover subject, strand, grade, term and offset-aware half-open release dates. Responses are explicit Pydantic models with `Cache-Control: no-store`.

## Eligibility and legacy handling

One service owns eligibility and formulas. Marking retries do not create additional assessment IDs, so one released assessment is counted once. Pre-release and malformed legacy rows are classified and excluded without mutation.

`GET /progress/student/{id}` is deprecated and compatibility-shaped; only released eligible scores affect counts/averages, and unreleased scores are masked. The unsafe sibling aggregate `GET /progress/summary` is deprecated and returns 410. New React screens do not call either route.

## Frontend integration

- `/learner/dashboard`: released count, average/latest score, supported subjects, recent released results.
- `/learner/progress`: summary, filters, subject and assessment-topic performance, accessible score history, comparable subject trend, cursor-paginated history.
- `/parent/progress`: explicit owned learner selection and the same supported analytics; assessment rows link to authorized parent detail.
- Requests are parallelized, stale responses are ignored after identity/filter changes, and no analytics response is persisted to browser storage.
- Unsupported streak, stars/achievements, duration, lesson completion, term completion, AI recommendations, corrections and question-level CBC strand claims are absent from authenticated analytics. Legacy preview streak/star/notification chips are hidden whenever the active identity is a verified learner.

## Security verification

Backend tests cover token-derived learner scope, parent ownership, sibling isolation, cross-parent not-found behavior, revoked sessions, released-only eligibility, legacy route masking/retirement, and no-store responses. The existing session layer continues to reject expired/revoked sessions. Learner query parameters cannot override identity.

## Database impact

Migration `20261110_04` adds only `(student_id,status,released_at,id)`. A fresh and copied SQLite migration reached head and the copied integrity check returned `ok`. `EXPLAIN QUERY PLAN` reports `SEARCH assessment_attempts USING INDEX ix_assessment_attempts_student_status_release_id` for the released-history pattern.

The active database was never migrated or opened for write. Before and after implementation it remained 122,880 bytes, mtime epoch `1794216561`, with SHA-256 `496560a31490ef473135b57d55fa6f9be2ae013d6092aae9d9a4ac6bffc22e8c`.

## Test evidence

Closing checks completed on 2026-11-11:

- Backend: 31 passed; the three previously documented framework deprecation warnings remain.
- React unit: 19 passed across 5 files.
- Full Playwright: 136 passed and 2 intentional mobile-only skips across desktop Chromium and mobile Chrome; no retries or failures in the closing run.
- TypeScript no-emit check and Vite production build: pass.
- Development Docker Compose images: pass.
- Server/production-style Docker Compose images, including the nginx React build: pass.
- Fresh and copied SQLite migrations: pass at `20261110_04`; copied integrity check `ok`.
- Query-plan check: the released-assessment lookup uses `ix_assessment_attempts_student_status_release_id`.
- `git diff --check`: pass.
- Rendered browser review: parent and learner analytics checked at desktop and mobile sizes; metric cards, filters, score history, topic grouping, history and parent detail action render without horizontal overflow.
- npm audit: 0 critical, 0 high and 2 moderate React Router advisories. This exactly matches the inherited Phase 2B baseline; npm offers only a breaking React Router 7 upgrade, so it was not force-applied during Phase 2C.

The original Playwright regression was caused by two Phase 2A tests that still treated `/progress` as an unauthenticated static preview. They were updated to verify the Phase 2C authentication boundary. A lifecycle assertion was also aligned to the generated assessment topic and made deterministic by waiting for real learner practice options. The final full run is clean; these were test-contract updates, not product regressions.

## Known limitations

No score corrections, normalized question-level CBC taxonomy, learning duration, streaks, achievements, trustworthy lesson completion, AI recommendations, cross-child comparisons, or general interaction performance are implemented. Subject/topic values remain historical free text. Summary aggregation reads the scoped learner history to validate JSON; the composite index bounds lookup cost, but large-scale precomputation is deferred until measured need.

## Phase 3 dependencies

Product/security/assessment owner acceptance, backup-tested deployment migration, production-like volume observation, and an explicit legacy Streamlit migration/sunset decision remain release dependencies. Normalized taxonomy and correction versioning require separate contracts.

## Recommendation

**CONDITIONAL GO** for staged deployment after product/security/assessment-owner acceptance, a backup-tested deployment migration, production-like volume observation, and explicit acceptance or remediation of the two inherited moderate React Router advisories. Any ownership leakage, unreleased-result influence, migration integrity failure, or unsupported metric claim changes this to NO GO.
