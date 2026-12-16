from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AdminDashboardOut(BaseModel):
    period: str
    period_start: datetime
    parents_total: int
    parents_active: int
    parents_suspended: int
    learners_total: int
    learners_active: int
    learners_restricted: int
    ai_requests: int
    ai_successful: int
    ai_failed: int
    estimated_cost: Decimal | None
    cost_currency: str | None
    ai_usage_complete: bool
    effective_live_ai_enabled: bool
    recent_security_events: int


class AdminParentItem(BaseModel):
    id: int
    full_name: str
    email: str | None
    is_active: bool
    suspended_at: datetime | None
    suspension_reason: str | None
    status_version: int
    learner_count: int
    consented_learner_count: int
    created_at: datetime


class AdminParentPage(BaseModel):
    items: list[AdminParentItem]
    next_cursor: int | None


class AdminParentDetail(AdminParentItem):
    verification_status: str | None
    recent_event_types: list[str]


class AdminLearnerItem(BaseModel):
    student_id: int
    learner_user_id: int | None
    parent_id: int | None
    parent_name: str | None
    display_name: str
    grade: int
    is_active: bool
    learning_access_enabled: bool
    suspended_at: datetime | None
    suspension_reason: str | None
    status_version: int
    consent_eligible: bool
    created_at: datetime


class AdminLearnerPage(BaseModel):
    items: list[AdminLearnerItem]
    next_cursor: int | None


class AccountStatusChange(BaseModel):
    reason: str = Field(min_length=8, max_length=240)
    expected_version: int = Field(ge=1)
    confirm: bool

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        return " ".join(value.split())


class SystemSettingsOut(BaseModel):
    version: int
    deployment_live_ai_enabled: bool
    runtime_live_ai_enabled: bool
    effective_live_ai_enabled: bool
    allowed_openai_models: list[str]
    deployment_allowed_openai_models: list[str]
    max_ai_requests_per_learner_per_day: int
    max_ai_requests_per_household_per_day: int
    max_questions_per_request: int
    max_marking_requests_per_hour: int
    max_daily_provider_spend_usd: Decimal | None
    academic_ai_enabled: bool
    bible_ai_enabled: bool
    learner_practice_enabled: bool
    parent_assignment_generation_enabled: bool
    ai_marking_enabled: bool
    pricing_version: str
    pricing_currency: str
    input_cost_per_million: Decimal | None
    cached_input_cost_per_million: Decimal | None
    output_cost_per_million: Decimal | None
    updated_at: datetime


class SystemSettingsUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=8, max_length=240)
    confirm_sensitive_change: bool = False
    runtime_live_ai_enabled: bool | None = None
    allowed_openai_models: list[str] | None = Field(
        default=None, min_length=1, max_length=10
    )
    max_ai_requests_per_learner_per_day: int | None = Field(default=None, ge=1, le=1000)
    max_ai_requests_per_household_per_day: int | None = Field(
        default=None, ge=1, le=5000
    )
    max_questions_per_request: int | None = Field(default=None, ge=1, le=10)
    max_marking_requests_per_hour: int | None = Field(default=None, ge=1, le=500)
    max_daily_provider_spend_usd: Decimal | None = Field(
        default=None, ge=Decimal("0.01"), le=Decimal(1000)
    )
    academic_ai_enabled: bool | None = None
    bible_ai_enabled: bool | None = None
    learner_practice_enabled: bool | None = None
    parent_assignment_generation_enabled: bool | None = None
    ai_marking_enabled: bool | None = None
    pricing_version: str | None = Field(default=None, min_length=2, max_length=40)
    input_cost_per_million: Decimal | None = Field(default=None, ge=0, le=1000)
    cached_input_cost_per_million: Decimal | None = Field(default=None, ge=0, le=1000)
    output_cost_per_million: Decimal | None = Field(default=None, ge=0, le=1000)


class AIUsageItem(BaseModel):
    id: int
    operation_type: str
    request_reference: str
    household_reference: int | None
    learner_reference: int | None
    model: str | None
    prompt_version: str | None
    provider_status: str
    input_tokens: int | None
    output_tokens: int | None
    cached_input_tokens: int | None
    provider_attempts: int
    duration_ms: int | None
    estimated_cost: Decimal | None
    pricing_version: str | None
    currency: str | None
    created_at: datetime


class AIUsagePage(BaseModel):
    items: list[AIUsageItem]
    next_cursor: int | None
    total_requests: int
    successful_requests: int
    failed_requests: int
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost: Decimal | None
    usage_complete: bool
    by_operation: list[dict]
    by_model: list[dict]
    highest_consuming_households: list[dict]
    quota_denials: int
    by_learner: list[dict]


class AdminAuditItem(BaseModel):
    id: int
    event_type: str
    outcome: str
    actor_reference: int | None
    target_reference: int | None
    target_type: str | None
    description: str
    created_at: datetime


class AdminAuditPage(BaseModel):
    items: list[AdminAuditItem]
    next_cursor: int | None


class AdminSystemHealthOut(BaseModel):
    status: Literal["healthy", "degraded", "unavailable", "unknown"]
    api: str
    database: str
    schema_revision: str
    expected_schema_revision: str
    schema_current: bool
    ai_provider: str
    effective_live_ai_enabled: bool
    recent_ai_failures: int
    admin_mfa: str
    warnings: list[str]
