# Phase 2C scoring and progress semantics

## Integrity findings

Phase 2B stores both scalar totals (`score`, `total_marks`) and the validated marked-question payload in `result_json`. The validator checks exact question IDs, immutable learner answers and original question content, bounded awarded marks, sum consistency, and score/percentage consistency (`backend/app/routes/assessment_workflow.py:138-170`). This is a sound basis for released-assessment analytics.

Scores are **normalizable**, not pre-normalized: raw marks and maximum marks are stored, and percentage is derived. Maximum marks are available. A zero score is valid when maximum marks are positive.

Question marks cannot reliably be associated with independent CBC strands. Each attempt has one assessment-level `topic`; question JSON has `skill_tested`, but that value is not a normalized CBC strand key. Analytics may inherit the assessment strand for every question only if explicitly labeled as assessment-level context.

## Canonical rules

1. A performance result becomes visible and countable only at `status=released` with `released_at` and valid positive maximum marks.
2. `released_at`, not creation or submission time, is the canonical analytics time.
3. Use the attempt's `grade`, `term`, `subject`, and `topic` snapshots. Do not reinterpret history using the learner's current grade.
4. Calculate percentage as `score / total_marks * 100`; retain full precision and round response values to two decimals.
5. Average normalized assessment percentages, rather than pooling raw marks.
6. At question level use `full_credit`, `partial_credit`, and `zero_credit`. Do not report “N correct” unless the product explicitly defines full-credit questions as correct and labels the rule.
7. Keep general activity counts separate from academic-performance metrics.
8. Treat absent metrics as unknown (`null`), not failure (`0`).

## Retries, idempotency, and duplicates

- Submission idempotency is enforced by submission request ID/version and conditional lifecycle transition. A retry does not create a second assessment fact.
- Marking request IDs and lifecycle transitions prevent a successful retry from being counted as a new assessment. Analytics count the assessment ID once.
- `marking_failed` is operational history only and never contributes a score.
- If marking is retried before release, the current validated result and current `marking_version` are the candidate result. Only the version that reaches release is authoritative.
- Audit events support investigation, but historical result bodies are not versioned. The system can identify the current released marking version; it cannot reconstruct every superseded score.

## Review, release, and corrections

Parent review is a lifecycle approval, not a score correction. There is no correction endpoint/model and no immutable corrected-result version. Consequently:

- no “parent corrected” flag or metric can be produced;
- a released result must not be silently edited to simulate a correction;
- future correction design should create an immutable correction/version, record actor/reason, require a new release, and define effective-version semantics;
- current aggregate queries should count one effective released result per assessment ID.

## Legacy/imported records

Rows predating Phase 2B may contain scores or result JSON without a valid release state. They are excluded by default. A future reconciliation utility should be explicit, dry-run capable, auditable, and separately approved; discovery does not modify those records.

Recommended classifications are:

- `authoritative_released` — qualifies for analytics.
- `workflow_incomplete` — valid current lifecycle but not released.
- `invalid_marks` — missing score or non-positive maximum.
- `legacy_unreconciled` — scored/result data without authoritative release evidence.
- `malformed_result` — scalar/result inconsistency or invalid JSON.

## Determinism and source precedence

Scalar `score` and `total_marks` are the efficient aggregate source after release. For a detail response, parse `result_json` and verify it still agrees with scalar totals. Any inconsistency excludes the row from aggregates and emits a server-side data-quality signal; APIs must not guess which value is right.

Audit events establish who performed submission, marking initiation, review, and release. They do not replace the assessment row as the current projection. Analytics endpoints remain read-only and must never repair records while serving a request.

