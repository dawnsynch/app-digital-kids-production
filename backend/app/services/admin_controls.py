from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import SessionLocal
from ..models import AIUsageEvent, SystemSetting

OPERATION_FIELDS = {
    "academic_ai": "academic_ai_enabled",
    "bible_ai": "bible_ai_enabled",
    "learner_practice": "learner_practice_enabled",
    "parent_assignment_generation": "parent_assignment_generation_enabled",
    "ai_marking": "ai_marking_enabled",
}


@dataclass(frozen=True)
class EffectiveAdminControls:
    deployment_live_ai_enabled: bool
    runtime_live_ai_enabled: bool
    effective_live_ai_enabled: bool
    allowed_models: frozenset[str]
    max_ai_requests_per_learner_per_day: int
    max_ai_requests_per_household_per_day: int
    max_questions_per_request: int
    max_marking_requests_per_hour: int
    max_daily_provider_spend_usd: Decimal | None
    operation_enabled: dict[str, bool]
    version: int


def get_or_create_system_settings(
    db: Session, config: Settings | None = None
) -> SystemSetting:
    config = config or get_settings()
    row = db.get(SystemSetting, 1)
    if row:
        return row
    row = SystemSetting(
        id=1,
        version=1,
        runtime_live_ai_enabled=False,
        allowed_openai_models=config.allowed_openai_models,
        max_ai_requests_per_learner_per_day=config.max_ai_requests_per_learner_per_day,
        max_ai_requests_per_household_per_day=config.max_ai_requests_per_household_per_day,
        max_questions_per_request=config.max_questions_per_request,
        max_marking_requests_per_hour=config.max_marking_requests_per_parent_per_hour,
        max_daily_provider_spend_usd=config.max_daily_provider_spend_usd,
        academic_ai_enabled=True,
        bible_ai_enabled=True,
        learner_practice_enabled=True,
        parent_assignment_generation_enabled=True,
        ai_marking_enabled=True,
        pricing_version="unconfigured",
        pricing_currency="USD",
        input_cost_per_million=config.openai_input_cost_per_million_usd,
        cached_input_cost_per_million=config.openai_cached_input_cost_per_million_usd,
        output_cost_per_million=config.openai_output_cost_per_million_usd,
    )
    db.add(row)
    db.flush()
    return row


def _settings_or_defaults(db: Session, config: Settings) -> SystemSetting:
    """Read effective defaults without causing ordinary requests to write settings."""
    row = db.get(SystemSetting, 1)
    if row:
        return row
    return SystemSetting(
        id=1,
        version=1,
        runtime_live_ai_enabled=False,
        allowed_openai_models=config.allowed_openai_models,
        max_ai_requests_per_learner_per_day=config.max_ai_requests_per_learner_per_day,
        max_ai_requests_per_household_per_day=config.max_ai_requests_per_household_per_day,
        max_questions_per_request=config.max_questions_per_request,
        max_marking_requests_per_hour=config.max_marking_requests_per_parent_per_hour,
        max_daily_provider_spend_usd=config.max_daily_provider_spend_usd,
        academic_ai_enabled=True,
        bible_ai_enabled=True,
        learner_practice_enabled=True,
        parent_assignment_generation_enabled=True,
        ai_marking_enabled=True,
        pricing_version="unconfigured",
        pricing_currency="USD",
        input_cost_per_million=config.openai_input_cost_per_million_usd,
        cached_input_cost_per_million=config.openai_cached_input_cost_per_million_usd,
        output_cost_per_million=config.openai_output_cost_per_million_usd,
    )


def effective_controls(
    db: Session, config: Settings | None = None
) -> EffectiveAdminControls:
    config = config or get_settings()
    row = _settings_or_defaults(db, config)
    deployment_models = {
        item.strip() for item in config.allowed_openai_models.split(",") if item.strip()
    }
    runtime_models = {
        item.strip() for item in row.allowed_openai_models.split(",") if item.strip()
    }
    allowed_models = deployment_models & runtime_models
    today = datetime.combine(
        datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc
    )
    spend = db.scalar(
        select(func.sum(AIUsageEvent.estimated_cost)).where(
            AIUsageEvent.created_at >= today
        )
    )
    budget_available = (
        row.max_daily_provider_spend_usd is None
        or spend is None
        or Decimal(spend) < row.max_daily_provider_spend_usd
    )
    return EffectiveAdminControls(
        deployment_live_ai_enabled=config.live_ai_processing_enabled,
        runtime_live_ai_enabled=row.runtime_live_ai_enabled,
        effective_live_ai_enabled=config.live_ai_processing_enabled
        and row.runtime_live_ai_enabled
        and budget_available,
        allowed_models=frozenset(allowed_models),
        max_ai_requests_per_learner_per_day=min(
            row.max_ai_requests_per_learner_per_day, 1000
        ),
        max_ai_requests_per_household_per_day=min(
            row.max_ai_requests_per_household_per_day, 5000
        ),
        max_questions_per_request=min(
            row.max_questions_per_request, config.max_questions_per_request
        ),
        max_marking_requests_per_hour=min(row.max_marking_requests_per_hour, 500),
        max_daily_provider_spend_usd=row.max_daily_provider_spend_usd,
        operation_enabled={
            name: bool(getattr(row, field)) for name, field in OPERATION_FIELDS.items()
        },
        version=row.version,
    )


def load_effective_controls() -> EffectiveAdminControls:
    with SessionLocal() as db:
        return effective_controls(db)


def require_operation_enabled(db: Session, operation: str) -> EffectiveAdminControls:
    controls = effective_controls(db)
    if not controls.operation_enabled.get(operation, False):
        raise HTTPException(
            status_code=503,
            detail="This learning capability is temporarily unavailable.",
        )
    return controls


def record_ai_usage(
    db: Session,
    *,
    operation_type: str,
    request_reference: str,
    parent_id: int | None,
    student_id: int | None,
    metadata: dict[str, Any] | None,
    provider_status: str = "success",
    duration_ms: int | None = None,
) -> AIUsageEvent:
    metadata = metadata or {}
    usage = metadata.get("token_usage") if isinstance(metadata.get("token_usage"), dict) else (
        metadata.get("usage") if isinstance(metadata.get("usage"), dict) else {}
    )
    row = _settings_or_defaults(db, get_settings())
    input_tokens = (
        usage.get("input_tokens")
        if isinstance(usage.get("input_tokens"), int)
        else None
    )
    output_tokens = (
        usage.get("output_tokens")
        if isinstance(usage.get("output_tokens"), int)
        else None
    )
    cost = None
    if (
        input_tokens is not None
        and output_tokens is not None
        and row.input_cost_per_million is not None
        and row.output_cost_per_million is not None
    ):
        cached_tokens = usage.get("cached_input_tokens") if isinstance(usage.get("cached_input_tokens"), int) else 0
        cached_tokens = min(cached_tokens, input_tokens)
        cached_price = row.cached_input_cost_per_million or row.input_cost_per_million
        cost = (
            Decimal(input_tokens - cached_tokens) * row.input_cost_per_million
            + Decimal(cached_tokens) * cached_price
            + Decimal(output_tokens) * row.output_cost_per_million
        ) / Decimal(1_000_000)
    event = AIUsageEvent(
        operation_type=operation_type,
        request_reference=request_reference[:100],
        parent_id=parent_id,
        student_id=student_id,
        model=None
        if metadata.get("model") in {None, "unknown"}
        else str(metadata["model"])[:100],
        prompt_version=str(
            metadata.get("generator_version")
            or metadata.get("prompt_version")
            or "unknown"
        )[:80],
        provider_status=provider_status,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_input_tokens=usage.get("cached_input_tokens")
        if isinstance(usage.get("cached_input_tokens"), int)
        else None,
        provider_attempts=int(metadata.get("generation_attempts") or 1),
        duration_ms=duration_ms,
        estimated_cost=cost,
        pricing_version=row.pricing_version if cost is not None else None,
        currency=row.pricing_currency if cost is not None else None,
    )
    db.add(event)
    return event
