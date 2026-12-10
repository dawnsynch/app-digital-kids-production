from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class EffectiveAIValues(BaseModel):
    household_daily_limit: int
    learner_daily_limit: int
    academic_lesson_daily_limit: int
    practice_daily_limit: int
    max_practice_questions: int
    allow_self_directed_generation: bool
    allow_bible_generation: bool
    household_cost_ceiling_usd: Decimal | None
    global_daily_spend_ceiling_usd: Decimal | None
    reset_at: datetime


class AllowanceUsage(BaseModel):
    total_used: int
    lessons_used: int
    practice_used: int
    household_used: int
    learner_remaining: int
    lesson_remaining: int
    practice_remaining: int
    household_remaining: int
    reset_at: datetime


class HouseholdAISettingsOut(BaseModel):
    version: int
    daily_generation_limit: int
    daily_cost_ceiling_usd: Decimal | None
    effective_daily_generation_limit: int
    effective_cost_ceiling_usd: Decimal | None
    platform_daily_generation_maximum: int
    platform_daily_spend_ceiling_usd: Decimal | None


class LearnerAISettingsOut(BaseModel):
    student_id: int
    learner_name: str
    grade: int
    version: int
    daily_academic_lesson_limit: int
    daily_practice_limit: int
    max_practice_questions: int
    allow_self_directed_generation: bool
    allow_bible_generation: bool
    effective: EffectiveAIValues
    usage: AllowanceUsage


class ParentAISettingsOut(BaseModel):
    household: HouseholdAISettingsOut
    learners: list[LearnerAISettingsOut]


class HouseholdAISettingsUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    daily_generation_limit: int = Field(ge=1, le=5000)
    daily_cost_ceiling_usd: Decimal | None = Field(default=None, ge=Decimal("0.01"), le=Decimal("1000"))
    reason: str = Field(min_length=8, max_length=240)


class LearnerAISettingsUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    daily_academic_lesson_limit: int = Field(ge=0, le=1000)
    daily_practice_limit: int = Field(ge=0, le=1000)
    max_practice_questions: int = Field(ge=1, le=10)
    allow_self_directed_generation: bool
    allow_bible_generation: bool
    reason: str = Field(min_length=8, max_length=240)


class AIUsageHistoryItem(BaseModel):
    id: int
    operation_type: str
    learner_reference: int | None
    provider_status: str
    input_tokens: int | None
    output_tokens: int | None
    cached_input_tokens: int | None
    estimated_cost_usd: Decimal | None
    cost_available: bool
    created_at: datetime


class LearnerUsageSummary(BaseModel):
    student_id: int
    learner_name: str
    requests: int
    estimated_cost_usd: Decimal | None
    cost_complete: bool


class OperationUsageSummary(BaseModel):
    operation_type: str
    requests: int
    estimated_cost_usd: Decimal | None
    cost_complete: bool


class ParentAIUsageOut(BaseModel):
    period: Literal["today", "7d", "30d"]
    period_start: datetime
    requests: int
    requests_today: int
    estimated_cost_usd: Decimal | None
    cost_complete: bool
    quota_denials_today: int
    by_learner: list[LearnerUsageSummary]
    by_operation: list[OperationUsageSummary]
    recent: list[AIUsageHistoryItem]
    next_cursor: int | None


class LearnerAIAllowanceOut(BaseModel):
    student_id: int
    effective: EffectiveAIValues
    usage: AllowanceUsage
