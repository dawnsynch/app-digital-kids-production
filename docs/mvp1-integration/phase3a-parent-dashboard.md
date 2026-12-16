# Phase 3A — Parent Dashboard Integration

## Outcome and recommendation

Phase 3A replaces the parent placeholder/default landing flow with a functional React dashboard backed by an authenticated FastAPI composition endpoint. It reuses the existing learner ownership, Phase 2B assessment lifecycle, and Phase 2C released-result definitions. It adds no learning feature, schema migration, assignment model, or active-database mutation.

**Recommendation:** GO for functional validation of Phase 3A. CONDITIONAL GO for Phase 3B assignment-management discovery and contract design only. Do not begin assignment implementation until its data ownership, lifecycle, authorization, audit, notification, pagination, and learner-visibility rules are approved.

## Reused contracts and business rules

- Parent identity and authorization come from the existing bearer token and `require_parent` dependency.
- Learner ownership uses the existing `Student.parent_id` boundary. An unowned or missing requested learner returns the same `404` response.
- Analytics call the canonical `build_summary` service extracted from the Phase 2C progress route. Only assessments with released results contribute to totals, average, latest score, and recent history.
- Review states reuse the Phase 2B lifecycle: `submitted`, `marking`, `marking_failed`, `needs_review`, and `marked`. Released assessments are not included in the pending action queue.
- Existing learner management, assessment review, detailed progress, logout, and session-expiry behavior are preserved.

## Backend composition contract

`GET /parent/dashboard`

Query parameters:

- `student_id` (optional): selects one owned learner. Without it, the most recently created owned learner is selected.
- `review_limit` (optional, default `5`, maximum `20`): bounds pending review items.
- `review_cursor` (optional): opaque cursor for the next stable review page.

The response contains:

- authenticated parent identity;
- at most 100 owned learners in stable newest-first order;
- the selected learner identifier or `null` for an empty family;
- canonical released-only summary and at most 10 recent released results for that learner;
- exact lifecycle counts for that learner;
- a bounded pending review page with an opaque next cursor.

The endpoint returns `Cache-Control: no-store`. Learner tokens receive `403`; expired or missing sessions receive `401`; cross-family learner identifiers receive `404`. The response does not expose model answers, prompts, parent guides, unreleased scores, or another family's identifiers.

## React integration

The typed API client now exposes `parentDashboard(...)` and matching TypeScript contracts. `useParentDashboard` owns loading, retry, learner switching, cursor pagination, and stale-request suppression. When the selected learner changes, the previous learner's metrics and queue are cleared before the next request, preventing sibling-data bleed.

The `/parent/dashboard` page provides:

- authenticated welcome and parent identity;
- owned learner cards and an accessible learner selector;
- released assessment count, average performance, and latest released score;
- exact pending lifecycle counts and a bounded action queue;
- recent released results;
- links to Manage Learners, Assessment Review, and Detailed Progress;
- loading, empty-family, empty-results, error/retry, switching, and session-expiry behavior;
- responsive desktop and mobile layouts with no unsupported streak, star, duration, achievement, or assignment claims.

Parent registration and sign-in now land on this route. Existing parent screens accept the selected learner through a query parameter where appropriate, without persisting a new cross-session selection state.

## Security and data boundaries

- The server derives the parent from the verified JWT; the client cannot nominate a parent ID.
- Every selected learner and assessment query is constrained by parent ownership.
- Metrics are calculated for one learner at a time and never aggregate siblings.
- Released analytics and pending review data remain separate.
- The dashboard client stores no additional durable credentials or learner state.
- Pagination and list limits prevent an unbounded dashboard response.

## Validation evidence

The verification gate covers:

- backend empty-family, one-learner scope, released-only metrics, lifecycle counts, stable pagination, bad cursors, cross-parent concealment, wrong-role, and expired-session cases;
- React identity, learner switching, stale-data clearing, loading, empty, failure/retry, logout, and typed client contracts;
- desktop and Pixel 5 end-to-end submission → pending review → marking/release → dashboard analytics;
- responsive rendering and horizontal-overflow checks;
- full backend, frontend unit, type, build, Playwright, Docker-development, and production-style image builds.

| Gate | Result |
| --- | --- |
| Backend pytest | **36 passed**, 3 inherited deprecation warnings (baseline was 31 passed) |
| React unit tests | **25 passed** across 6 files (baseline was 19 passed) |
| TypeScript | **PASS** (`tsc -b --noEmit`) |
| Vite production build | **PASS**, 189 modules transformed |
| Focused Phase 3A lifecycle | **2 passed** across desktop and mobile, with visual captures |
| Corrected learner-profile regression | **18 passed** across desktop and mobile |
| Full Playwright | **136 passed, 2 intentional skips** out of 138; no regression from baseline |
| Docker development build | **PASS** |
| Docker production-style build | **PASS** |
| Live Docker smoke test | **PASS**: web `200`, API healthy, OpenAPI contains `/parent/dashboard` |
| SQLite preservation | **PASS**: SHA-256 remained `e17e712ad28e045ffe422f93839491721841dc6d53577740b4d1ce90dc320bc1` before/after startup; 253,952 bytes; `PRAGMA integrity_check` = `ok`; revision `20261110_04` |
| Dependency audit | 0 critical, 0 high, **2 inherited moderate** React Router advisories |
| Diff hygiene | **PASS** (`git diff --check`) |

The first scoped regression run produced four failures (the same two assertions at desktop and mobile) because legacy Phase 1B tests still expected learner-management cards directly after login. The new approved landing route is the dashboard. Those tests were updated to select **Manage Learners** and then passed 18/18; this was an obsolete test expectation, not a product regression.

Playwright is used because the Browser plugin is unavailable in this environment. All automated browser and backend tests use generated temporary SQLite databases and mock AI. The active database was only read for preservation checks and normal application startup; Phase 3A introduced no schema revision and did not reset or modify its records.

## Known limitations and Phase 3B dependencies

- The dashboard is a read-only composition view; review actions remain on the existing assessment pages.
- Parent selection is memory/request scoped; no new database preference was added.
- SQLite remains the supported initial store. PostgreSQL migration remains a separate milestone.
- The existing assessment list endpoint is retained for compatibility; the dashboard itself uses a bounded cursor page.
- Assignment management is not represented by the current schema or APIs. Phase 3B requires an approved assignment definition, learner targeting rules, due-date/time-zone semantics, status transitions, edit/delete policy, audit requirements, notification behavior, and parent/learner visibility before implementation.
- `npm audit --omit=dev` continues to report two moderate React Router advisories. The offered automated remediation upgrades to React Router 7 and is a breaking change, so it is tracked as inherited dependency work rather than forced into this integration phase.
