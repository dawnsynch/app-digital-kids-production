# Phase 2C implementation backlog

This backlog is the proposed sequence after discovery approval. It does not authorize implementation. PostgreSQL, new learning modules, achievements, curriculum completion, streaks, and result correction remain out of scope.

## Milestone 0 — contract approval and data profiling

1. Product/assessment owner approves the macro-average, released-only cohort, thresholds, sample sizes, and terminology “assessment strand/topic.”
2. Security owner approves learner self-scope, parent ownership concealment, no implicit admin access, and cache policy.
3. Run a read-only profiling command against a copied/test database—not the active database—to count authoritative, unreleased, invalid-mark, legacy-unreconciled, malformed-result, and free-text subject/topic variants.
4. Record `EXPLAIN QUERY PLAN` for summary, history, subject, and strand queries at representative volumes.

**Exit:** formulas and contracts approved; no unexplained legacy cohort; index decision supported by evidence.

## Milestone 1 — backend query layer and schemas

1. Add explicit Pydantic schemas from `04-progress-api-contracts.md`.
2. Implement one reusable authoritative-cohort query builder with learner, ownership, release, valid-marks, date, grade, term, subject, and strand predicates.
3. Aggregate scalar score fields in SQL; avoid loading ORM collections and avoid parsing JSON for summary/group queries.
4. Implement stable `(released_at, id)` opaque cursor pagination.
5. Implement deterministic formulas and data-quality classifications in a pure service layer.
6. Add structured latency/row-count logs without learner content.

**Exit:** service/query unit tests pass; no N+1 query; no route yet exposes unreviewed contracts.

## Milestone 2 — minimal SQLite index migration, if measurements justify it

1. Add `(student_id, status, released_at, id)` to `assessment_attempts`.
2. Consider subject/topic-specific composite indexes only if measured plans/latency require them; avoid speculative index proliferation.
3. If interaction activity is included, measure `(student_id, created_at, id)` before adding it.
4. Verify upgrade/downgrade on fresh and copied SQLite databases and preserve existing volume/database handling.

**Exit:** migration rehearsal passes and query-plan evidence is captured. No new analytics table is introduced.

## Milestone 3 — role-aware API routes

1. Implement learner summary/history/subjects/strands/trend using token-derived learner ID.
2. Implement parent equivalents using ownership-filtered learner lookup.
3. Implement assessment-release activity first; add general interactions only after provenance/status semantics are approved.
4. Add OpenAPI examples, error contracts, boundary validation, and secure cache headers.
5. Keep legacy endpoints unchanged until consumers are migrated; document deprecation plan separately.

**Exit:** backend security, formula, pagination, empty-state, and performance acceptance tests pass.

## Milestone 4 — typed React integration

1. Add the response types and role-specific methods to `frontend/src/api/types.ts` and `frontend/src/api/client.ts`.
2. Add pure API-to-view-model mappers with UTC-to-`Africa/Nairobi` display formatting.
3. Protect the learner progress route with `LearnerRoute`.
4. Connect only supported Progress/Dashboard components; remove or explicitly label preview-only statistics.
5. Implement parent Dashboard/Progress routes only from approved designs and existing branding; keep Parent Assessments intact.
6. Add loading, empty, insufficient-data, error, session-expired, retry, and stale-request behavior.

**Exit:** no authenticated analytics surface displays fixture values as real data; responsive and accessibility regressions are absent.

## Milestone 5 — staged validation and cutover

1. Run full backend, unit, Playwright, TypeScript/Vite, Docker, migration, and npm audit baselines.
2. Compare known fixture calculations to API and UI output, including partial credit and zero scores.
3. Validate copied production-like SQLite data read-only before rollout.
4. Observe query latency/row counts and errors during a limited rollout.
5. Migrate Streamlit/legacy consumers or retain their endpoints with an explicit sunset owner/date.

**Exit:** acceptance criteria in `08-testing-and-acceptance-criteria.md` pass; release owner issues implementation GO.

## Deferred enhancements

- Normalized CBC subject/strand/skill taxonomy.
- Immutable corrected-result versions and correction release workflow.
- Trusted duration/session tracking and lesson completion semantics.
- Achievement/badge/streak domain models.
- Precomputed analytics/materialized views (only if real volume proves necessary).
- PostgreSQL migration as its own milestone.

## Dependency and risk register

| Risk/dependency | Impact | Mitigation/decision gate |
|---|---|---|
| Free-text subject/topic variants | Split or misleading groups | Profile first; approve canonical map without mutating history. |
| Unreleased data enters aggregates | Child confidentiality breach | One shared cohort builder and negative tests at every route. |
| Missing `student_id` analytics index | Slow history/aggregate queries | Measure copied data; add one minimal composite index if needed. |
| JSON parsing at scale | CPU/latency and malformed rows | Use scalar totals for aggregates; parse only detail, classify errors. |
| Sibling cache leakage | Privacy breach | Per-user/learner keys, clear on switch/logout, E2E isolation tests. |
| Mock UI appears as real data | Trust/product harm | Screen inventory gate and fixture-removal assertions. |
| Legacy records silently included | Incorrect progress | Default exclusion and auditable reconciliation backlog. |
| “Progress” mixes mastery/completion | Misleading claims | Use precise labels and separate activity from performance. |

