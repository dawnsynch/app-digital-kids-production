# Phase 2C progress API contracts

## Conventions

These contracts are implemented in Phase 2C. Assessment activity is intentionally limited to `assessment_released`; untrusted general learning interactions remain deferred.

- Prefix: `/progress` to match the existing router.
- Learner endpoints derive `student_id` exclusively from the authenticated learner token/session; they never accept a learner ID.
- Parent endpoints accept an owned `student_id` and resolve it in the same ownership-filtered query.
- Academic queries use only the authoritative released cohort.
- Timestamps are UTC ISO 8601. `released_from` is inclusive and `released_to` is exclusive; offsets are mandatory.
- Page ordering is deterministic. `cursor` is an opaque server value based on `(released_at, assessment_id)`; default `limit=20`, maximum `100`.
- Optional filters: `subject`, `strand`, `grade`, `term`, `released_from`, `released_to`. Invalid combinations return `422`.
- Empty valid scopes return `200`, empty arrays, nullable aggregates, and an explicit sample size.
- Cross-owner and nonexistent parent learner IDs both return `404`; unauthenticated is `401`; wrong role is `403`.
- Responses must use explicit Pydantic models and must not expose `Student`, parent IDs, answer text, expected answers, audit metadata, or unreleased state.

## Endpoint matrix

| Role | Method and path | Purpose |
|---|---|---|
| Learner | `GET /progress/learner/summary` | Own released assessment summary and practice areas |
| Learner | `GET /progress/learner/assessments` | Own cursor-paginated assessment history |
| Learner | `GET /progress/learner/subjects` | Own subject aggregates |
| Learner | `GET /progress/learner/strands` | Own subject/strand aggregates |
| Learner | `GET /progress/learner/trend` | Own comparable performance trend |
| Learner | `GET /progress/learner/activity` | Own recent activity; assessment-only is acceptable first slice |
| Parent | `GET /progress/parent/learners/{student_id}/summary` | Summary for one owned learner |
| Parent | `GET /progress/parent/learners/{student_id}/assessments` | Owned learner history |
| Parent | `GET /progress/parent/learners/{student_id}/subjects` | Owned learner subject aggregates |
| Parent | `GET /progress/parent/learners/{student_id}/strands` | Owned learner strand aggregates |
| Parent | `GET /progress/parent/learners/{student_id}/trend` | Owned learner trend |
| Parent | `GET /progress/parent/learners/{student_id}/activity` | Owned learner activity summary/feed |

Learner routes require `require_learner`. Parent routes require `require_parent` plus an ownership-filtered `Student.id == student_id AND Student.parent_id == current_user.id` lookup. No admin access is implied by these routes. If an admin analytics use case is later approved, it needs separate routes, permission, audit, and minimization policy.

## Proposed Pydantic contracts

Equivalent Python definitions should use constrained enums and decimals/floats with bounds. The following shape is normative even though names may be aligned during implementation:

```python
class AnalyticsScope(BaseModel):
    learner_id: int
    released_from: datetime | None
    released_to: datetime | None
    subject: str | None
    strand: str | None
    grade: int | None
    term: int | None

class DataQualitySummary(BaseModel):
    included_released_assessments: int
    excluded_unreleased: int
    excluded_invalid_marks: int
    excluded_legacy_unreconciled: int

class PracticeArea(BaseModel):
    dimension: Literal["subject", "strand"]
    subject: str
    strand: str | None = None
    average_percentage: float
    assessment_count: int
    latest_percentage: float
    last_released_at: datetime
    reason: Literal["average_below_threshold"]

class ProgressSummaryResponse(BaseModel):
    scope: AnalyticsScope
    completed_assessments: int
    average_percentage: float | None
    latest_percentage: float | None
    last_released_at: datetime | None
    practice_areas: list[PracticeArea]
    practice_areas_status: Literal["available", "insufficient_data", "no_qualifying_areas"]
    data_quality: DataQualitySummary

class AssessmentHistoryItem(BaseModel):
    assessment_id: int
    grade: int
    term: int
    subject: str
    strand: str
    score: float
    total_marks: float
    percentage: float
    submitted_at: datetime
    marking_completed_at: datetime
    released_at: datetime
    marking_version: int

class AssessmentHistoryPage(BaseModel):
    items: list[AssessmentHistoryItem]
    next_cursor: str | None

class PerformanceGroup(BaseModel):
    subject: str
    strand: str | None = None
    average_percentage: float
    assessment_count: int
    latest_percentage: float
    last_released_at: datetime
    classification: Literal["strong", "developing", "needs_practice", "insufficient_data"]

class PerformanceGroupResponse(BaseModel):
    scope: AnalyticsScope
    items: list[PerformanceGroup]
    data_quality: DataQualitySummary

class TrendWindow(BaseModel):
    average_percentage: float
    assessment_count: int
    released_from: datetime
    released_to: datetime

class PerformanceTrendResponse(BaseModel):
    scope: AnalyticsScope
    status: Literal["available", "insufficient_data"]
    dimension: Literal["subject", "strand"]
    key: str
    earlier: TrendWindow | None
    later: TrendWindow | None
    delta_percentage_points: float | None
    direction: Literal["improving", "stable", "declining"] | None
    points: list[AssessmentHistoryItem]

class AssessmentActivity(BaseModel):
    kind: Literal["assessment_released"]
    occurred_at: datetime
    assessment_id: int
    subject: str
    strand: str
    percentage: float

class LearningInteractionActivity(BaseModel):
    kind: Literal["learning_interaction"]
    occurred_at: datetime
    interaction_id: int
    module_name: str
    status: str
    title: str

class ActivityPage(BaseModel):
    items: list[AssessmentActivity | LearningInteractionActivity]
    next_cursor: str | None
```

The public contract should not expose excluded assessment IDs or lifecycle details in `DataQualitySummary`; the counters are sufficient.

## Per-endpoint parameters and behavior

### Summary

Accepts the shared filters except pagination. Returns `ProgressSummaryResponse`. A learner with no released work receives counts of zero and `null` averages. Unreleased assessments do not change the response other than a non-identifying excluded counter.

### Assessments

Accepts shared filters plus `cursor` and `limit`. Returns `AssessmentHistoryPage`, ordered newest release first. It must not return answers or marking feedback; existing released feedback detail remains the appropriate endpoint for those fields.

### Subjects and strands

Accept shared date/grade/term filters. Subjects may additionally filter `subject`; strands require or permit subject and strand filters. Return `PerformanceGroupResponse`, sorted by canonical label for stable rendering. Groups with one/two samples are returned as `insufficient_data`, not hidden.

### Trend

Requires `dimension=subject|strand` and `key`; a strand request also requires `subject`. Optional `window_size` defaults to `10`, allowed `4..20`. Returns the formula defined in `02-analytics-metric-definitions.md` and the exact points used.

### Activity

Accepts `kind=assessment_released|learning_interaction|all`, date filters, cursor, and limit. Assessment items are measured performance; interaction items never contain a percentage. If interaction provenance is deferred, support only `assessment_released` and reject other values with `422` rather than returning misleading data.

## Legacy transition

`GET /progress/student/{student_id}` is marked deprecated and retains its response shape, but averages/counts include only eligible released results and unreleased rows have score fields masked. Its existing ownership dependency remains enforced. `GET /progress/summary` is marked deprecated and returns `410 Gone` because its cross-sibling family aggregation cannot satisfy the approved isolation contract. React uses only the role-specific contracts.

