# Phase 2C analytics metric definitions

## Shared rules

All academic-performance metrics use the authoritative released cohort defined in `01-current-data-model-assessment.md`. Percentages are calculated from the stored score and positive total marks, rounded only in the response to two decimal places. Calculations should retain full precision internally.

The primary average is a **macro-average**: the arithmetic mean of per-assessment percentages. It gives each assessment equal weight and avoids silently favoring longer assessments. A pooled-points/weighted average is not part of MVP 1 and must not be labeled “average score” if later added.

Dates are ISO 8601 UTC timestamps. Filters use `[released_from, released_to)` (inclusive lower, exclusive upper bound). The React client may display dates in `Africa/Nairobi`, but aggregation boundaries remain explicit UTC unless the API contract later introduces a required timezone parameter.

Missing data is `null` or an empty collection, never a fabricated zero. Zero-score assessments with `total_marks > 0` are valid and included. Assessments with `total_marks <= 0` are excluded from performance and counted in `data_quality.excluded_invalid_marks`.

Parent-corrected results are not supported today. If correction is introduced, the effective result must be a separately released immutable version that supersedes the prior version for current aggregates while retaining audit history. Until then, no API may imply correction semantics.

## Metric contracts

### 1. Completed released assessments

- **Meaning:** number of assessment attempts whose reviewed result was released to the learner.
- **Formula:** `COUNT(authoritative released cohort)`.
- **Minimum sample:** none; `0` is valid.
- **Exclusions:** all non-released lifecycle states and invalid score/marks records.
- **Response:** `completed_assessments: integer` plus the applied scope and data-quality counts.

This is assessed-practice completion. It is not “lessons completed.” General learning interactions must be presented separately.

### 2. Average assessment score

- **Meaning:** typical normalized performance across released assessments.
- **Formula:** `AVG((score / total_marks) * 100)` over the authoritative cohort.
- **Minimum sample:** one valid released assessment.
- **Missing:** `average_percentage: null`, `sample_size: 0`.
- **Response:** decimal percentage, sample size, and latest released timestamp.

### 3. Subject performance

- **Meaning:** released assessment performance grouped by assessment-time subject.
- **Formula:** macro-average per exact canonicalized subject label; also return sample size, latest percentage, and last release time.
- **Minimum sample:** one for display; three for a practice-area classification.
- **Response item:** `{ subject, average_percentage, assessment_count, latest_percentage, last_released_at, classification }`.
- **Classification:** `insufficient_data` below three samples; otherwise `strong >= 80`, `developing >= 70 and < 80`, `needs_practice < 70`. Thresholds are product defaults and must remain named configuration, not buried constants.

Historical free-text aliases must not be merged without an approved canonicalization map.

### 4. CBC strand performance

- **Meaning:** released assessment performance grouped by the assessment-level `topic`/strand snapshot.
- **Formula:** same macro-average as subject, grouped within subject by `topic`.
- **Minimum sample:** one for display; three for classification/recommendation.
- **Response item:** `{ subject, strand, average_percentage, assessment_count, latest_percentage, last_released_at, classification }`.

This must be labeled “assessment strand/topic” until a normalized CBC taxonomy exists. Question-level strand claims are not supported.

### 5. Performance history

- **Meaning:** chronological evidence of released assessed work.
- **Formula:** one row per authoritative assessment, ordered by `(released_at DESC, id DESC)`.
- **Minimum sample:** none.
- **Response item:** assessment ID, grade, term, subject, strand, score, total marks, percentage, submitted/marked/released timestamps, and marking version.
- **Pagination:** opaque cursor encoding the ordering tuple; default 20, maximum 100.

### 6. Recent learning activity

- **Meaning:** a feed of learning events, explicitly distinguishing measured assessment performance from general activity.
- **Assessment event:** released assessment with score and release time.
- **Interaction event:** a `LearningInteraction` with module/status/time; it has no academic score and is not included in performance averages.
- **Minimum sample:** none.
- **Response:** discriminated union with `kind: assessment_released | learning_interaction`, cursor paginated.

Because interaction records are mutable and may be client-created, the UI must label them as activity, not verified mastery. The smallest first implementation may ship assessment events only and add interactions after provenance rules are agreed.

### 7. Improvement over time

- **Meaning:** change between earlier and later comparable released work.
- **Formula:** within a selected subject or strand, order by release time; split the most recent even-sized window into equal earlier/later halves; `delta_percentage_points = later_macro_average - earlier_macro_average`.
- **Default window:** up to the most recent 10 assessments, dropping the oldest item when the count is odd.
- **Minimum sample:** four total (at least two per half).
- **Missing:** `{ status: "insufficient_data", delta_percentage_points: null }`.
- **Response:** dimension/key, earlier and later averages/sample sizes/date ranges, delta, and `improving | stable | declining`; stable is within ±2 percentage points.

An overall cross-subject trend may be displayed as descriptive history, but must not be used to make a subject-specific improvement claim.

### 8. Areas requiring additional practice

- **Meaning:** subjects/strands with enough released evidence and low average performance.
- **Formula:** subject/strand groups with at least three assessments and macro-average below 70%; order by lowest average, then most recent activity.
- **Minimum sample:** three within the group.
- **Missing:** empty array with `reason: no_qualifying_areas` or `insufficient_data`.
- **Response item:** dimension, subject, optional strand, average percentage, sample size, latest percentage, last released time, and deterministic reason code.

AI-generated `weak_areas` may be returned only as per-assessment feedback. They are not stable aggregation keys and must not drive this metric.

## Data-quality envelope

Every summary/aggregate response should include:

```json
{
  "data_quality": {
    "included_released_assessments": 4,
    "excluded_unreleased": 2,
    "excluded_invalid_marks": 0,
    "excluded_legacy_unreconciled": 1
  }
}
```

This makes missing history explainable without leaking unreleased content. Learner-facing UI need not display all counters, but logs and parent/admin diagnostics can use them.

