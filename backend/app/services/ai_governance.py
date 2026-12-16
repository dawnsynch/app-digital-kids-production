from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal
from ..models import (
    AIProviderAttempt,
    AIUsageEvent,
    AIUsageReservation,
    HouseholdAISetting,
    LearnerAISetting,
    Student,
    utc_now,
)
from .admin_controls import EffectiveAdminControls, effective_controls, record_ai_usage


@dataclass(frozen=True)
class AIOperationDefinition:
    identifier: str
    admin_operation: str
    category: Literal["lesson", "practice", "assignment", "marking", "legacy"]
    maximum_exposure_usd: Decimal
    learner_initiated: bool = False


OPERATION_REGISTRY: dict[str, AIOperationDefinition] = {
    "academic_question_generation": AIOperationDefinition("academic_question_generation", "academic_ai", "practice", Decimal("0.15")),
    "academic_lesson_generation": AIOperationDefinition("academic_lesson_generation", "academic_ai", "lesson", Decimal("0.25"), True),
    "practice_question_generation": AIOperationDefinition("practice_question_generation", "learner_practice", "practice", Decimal("0.15"), True),
    "parent_assignment_generation": AIOperationDefinition("parent_assignment_generation", "parent_assignment_generation", "assignment", Decimal("0.15")),
    "assessment_marking": AIOperationDefinition("assessment_marking", "ai_marking", "marking", Decimal("0.15")),
    "ai_marking": AIOperationDefinition("ai_marking", "ai_marking", "marking", Decimal("0.15")),
    "bible_lesson_generation": AIOperationDefinition("bible_lesson_generation", "bible_ai", "lesson", Decimal("0.25"), True),
    "coding_lesson_generation": AIOperationDefinition("coding_lesson_generation", "academic_ai", "legacy", Decimal("0.20"), True),
    "spiritual_lesson_generation": AIOperationDefinition("spiritual_lesson_generation", "bible_ai", "legacy", Decimal("0.20"), True),
    "hobby_activity_generation": AIOperationDefinition("hobby_activity_generation", "academic_ai", "legacy", Decimal("0.20"), True),
}

COUNTED_STATES = ("reserved", "in_progress", "completed", "reconciled", "uncertain")
GENERATION_CATEGORIES = ("lesson", "practice", "assignment", "legacy")
GENERATION_OPERATION_TYPES = tuple(
    definition.identifier for definition in OPERATION_REGISTRY.values() if definition.category in GENERATION_CATEGORIES
)


@dataclass(frozen=True)
class EffectiveLearnerPolicy:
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
    admin_version: int
    household_version: int
    learner_version: int


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def daily_window() -> tuple[datetime, datetime]:
    zone = ZoneInfo(get_settings().tz)
    local_now = datetime.now(zone)
    start_local = datetime.combine(local_now.date(), time.min, tzinfo=zone)
    return start_local.astimezone(timezone.utc), (start_local + timedelta(days=1)).astimezone(timezone.utc)


def household_defaults(controls: EffectiveAdminControls) -> dict[str, Any]:
    return {
        "daily_generation_limit": controls.max_ai_requests_per_household_per_day,
        "daily_cost_ceiling_usd": controls.max_daily_provider_spend_usd,
    }


def learner_defaults(controls: EffectiveAdminControls) -> dict[str, Any]:
    return {
        "daily_academic_lesson_limit": controls.max_ai_requests_per_learner_per_day,
        "daily_practice_limit": controls.max_ai_requests_per_learner_per_day,
        "max_practice_questions": controls.max_questions_per_request,
        "allow_self_directed_generation": True,
        "allow_bible_generation": True,
    }


def get_or_create_household_settings(db: Session, parent_id: int, controls: EffectiveAdminControls | None = None) -> HouseholdAISetting:
    row = db.scalar(select(HouseholdAISetting).where(HouseholdAISetting.parent_id == parent_id))
    if row:
        return row
    controls = controls or effective_controls(db)
    row = HouseholdAISetting(parent_id=parent_id, version=1, **household_defaults(controls))
    db.add(row)
    db.flush()
    return row


def get_or_create_learner_settings(
    db: Session, parent_id: int, student_id: int, controls: EffectiveAdminControls | None = None,
) -> LearnerAISetting:
    row = db.scalar(select(LearnerAISetting).where(LearnerAISetting.student_id == student_id))
    if row:
        return row
    controls = controls or effective_controls(db)
    row = LearnerAISetting(parent_id=parent_id, student_id=student_id, version=1, **learner_defaults(controls))
    db.add(row)
    db.flush()
    return row


def resolve_effective_policy(db: Session, parent_id: int, student_id: int) -> EffectiveLearnerPolicy:
    controls = effective_controls(db)
    household = get_or_create_household_settings(db, parent_id, controls)
    learner = get_or_create_learner_settings(db, parent_id, student_id, controls)
    _, reset_at = daily_window()
    return EffectiveLearnerPolicy(
        household_daily_limit=min(household.daily_generation_limit, controls.max_ai_requests_per_household_per_day),
        learner_daily_limit=controls.max_ai_requests_per_learner_per_day,
        academic_lesson_daily_limit=min(learner.daily_academic_lesson_limit, controls.max_ai_requests_per_learner_per_day),
        practice_daily_limit=min(learner.daily_practice_limit, controls.max_ai_requests_per_learner_per_day),
        max_practice_questions=min(learner.max_practice_questions, controls.max_questions_per_request),
        allow_self_directed_generation=bool(learner.allow_self_directed_generation and controls.operation_enabled.get("academic_ai", False)),
        allow_bible_generation=bool(learner.allow_bible_generation and controls.operation_enabled.get("bible_ai", False)),
        household_cost_ceiling_usd=(
            min(household.daily_cost_ceiling_usd, controls.max_daily_provider_spend_usd)
            if household.daily_cost_ceiling_usd is not None and controls.max_daily_provider_spend_usd is not None
            else household.daily_cost_ceiling_usd
        ),
        global_daily_spend_ceiling_usd=controls.max_daily_provider_spend_usd,
        reset_at=reset_at,
        admin_version=controls.version,
        household_version=household.version,
        learner_version=learner.version,
    )


def _error(code: str, message: str, reset_at: datetime | None = None, status_code: int = 429) -> HTTPException:
    detail: dict[str, Any] = {"code": code, "message": message}
    if reset_at:
        detail["reset_at"] = reset_at.isoformat()
    return HTTPException(status_code=status_code, detail=detail, headers={"X-AI-Denial-Code": code})


def _reservation_total(db: Session, *, parent_id: int | None = None, student_id: int | None = None, operation_types: tuple[str, ...] | None = None) -> int:
    start, _ = daily_window()
    filters = [AIUsageReservation.created_at >= start, AIUsageReservation.state.in_(COUNTED_STATES)]
    if parent_id is not None:
        filters.append(AIUsageReservation.parent_id == parent_id)
    if student_id is not None:
        filters.append(AIUsageReservation.student_id == student_id)
    if operation_types:
        filters.append(AIUsageReservation.operation_type.in_(operation_types))
    return int(db.scalar(select(func.coalesce(func.sum(AIUsageReservation.request_units), 0)).where(*filters)) or 0)


def _reserved_spend(db: Session, parent_id: int | None = None) -> Decimal:
    start, _ = daily_window()
    filters = [AIUsageReservation.created_at >= start, AIUsageReservation.state.in_(COUNTED_STATES)]
    if parent_id is not None:
        filters.append(AIUsageReservation.parent_id == parent_id)
    value = db.scalar(select(func.coalesce(func.sum(func.coalesce(AIUsageReservation.actual_cost_usd, AIUsageReservation.reserved_cost_usd)), 0)).where(*filters))
    return Decimal(str(value or 0))


def _recover_expired(db: Session, now: datetime) -> None:
    db.execute(
        update(AIUsageReservation)
        .where(AIUsageReservation.state == "reserved", AIUsageReservation.expires_at < now)
        .values(state="expired", request_units=0, reserved_cost_usd=Decimal("0"), updated_at=now)
    )
    db.execute(
        update(AIUsageReservation)
        .where(AIUsageReservation.state == "in_progress", AIUsageReservation.expires_at < now)
        .values(state="uncertain", request_units=0, updated_at=now)
    )


def _advisory_lock_key(scope: str) -> int:
    """Return a stable signed bigint suitable for pg_advisory_xact_lock."""
    return int.from_bytes(hashlib.blake2b(scope.encode("utf-8"), digest_size=8).digest(), "big", signed=True)


def _serialize_reservation_checks(db: Session, parent_id: int) -> None:
    """Serialize global then household quota checks for the short reservation transaction."""
    if not db.bind or db.bind.dialect.name != "postgresql":
        return
    for scope in ("ai-reservation:global", f"ai-reservation:household:{parent_id}"):
        db.execute(text("SELECT pg_advisory_xact_lock(:lock_key)"), {"lock_key": _advisory_lock_key(scope)})


def _deny(
    db: Session, *, operation_type: str, request_reference: str, parent_id: int, student_id: int | None,
    code: str, message: str, reset_at: datetime | None = None, status_code: int = 429,
) -> None:
    now = utc_now()
    db.add(AIUsageReservation(
        operation_type=operation_type, request_reference=request_reference[:100], parent_id=parent_id,
        student_id=student_id, state="denied", request_units=0, reserved_cost_usd=Decimal("0"),
        denial_code=code, created_at=now, updated_at=now, expires_at=now,
    ))
    db.commit()
    raise _error(code, message, reset_at, status_code)


def reserve_ai_operation(
    *, operation_type: str, request_reference: str, parent_id: int, student_id: int | None,
    question_count: int | None = None,
) -> AIUsageReservation:
    definition = OPERATION_REGISTRY.get(operation_type)
    if definition is None:
        raise _error("AI_OPERATION_UNKNOWN", "This AI operation is not registered.", status_code=503)
    config = get_settings()
    now = utc_now()
    with SessionLocal() as db:
        if db.bind and db.bind.dialect.name == "sqlite":
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        else:
            _serialize_reservation_checks(db, parent_id)
        existing = db.scalar(select(AIUsageReservation).where(
            AIUsageReservation.operation_type == operation_type,
            AIUsageReservation.request_reference == request_reference[:100],
            AIUsageReservation.parent_id == parent_id,
        ))
        if existing:
            raise _error("AI_REQUEST_ALREADY_RESERVED", "This AI request is already being processed.", status_code=409)
        _recover_expired(db, now)
        controls = effective_controls(db)
        if not controls.operation_enabled.get(definition.admin_operation, False):
            _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                  student_id=student_id, code="AI_GLOBALLY_DISABLED", message="AI generation is temporarily unavailable.", status_code=503)
        student = db.get(Student, student_id) if student_id is not None else None
        if student_id is not None and (student is None or student.parent_id != parent_id):
            raise _error("AI_HOUSEHOLD_MISMATCH", "Learner access is not available.", status_code=403)
        policy = resolve_effective_policy(db, parent_id, student_id) if student_id is not None else None
        _, reset_at = daily_window()
        if policy and operation_type == "bible_lesson_generation" and not policy.allow_bible_generation:
            _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                  student_id=student_id, code="BIBLE_AI_DISABLED_BY_PARENT", message="Your parent has disabled new Bible lesson generation.")
        if policy and definition.learner_initiated and not policy.allow_self_directed_generation:
            _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                  student_id=student_id, code="AI_DISABLED_BY_PARENT", message="Your parent has disabled new AI generation.")
        if policy and question_count is not None and definition.category == "practice" and question_count > policy.max_practice_questions:
            _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                  student_id=student_id, code="AI_QUESTION_LIMIT", message="The requested question count exceeds the allowed maximum.")

        if student_id is not None:
            all_used = _reservation_total(db, student_id=student_id, operation_types=GENERATION_OPERATION_TYPES)
            if policy and all_used >= policy.learner_daily_limit:
                _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                      student_id=student_id, code="AI_LEARNER_DAILY_LIMIT", message="Your daily AI allowance has been used.", reset_at=reset_at)
            if policy and definition.category == "lesson":
                used = _reservation_total(db, student_id=student_id, operation_types=("academic_lesson_generation", "bible_lesson_generation"))
                if used >= policy.academic_lesson_daily_limit:
                    _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                          student_id=student_id, code="AI_LESSON_DAILY_LIMIT", message="Your daily AI lesson allowance has been used. You can continue reading saved lessons.", reset_at=reset_at)
            if policy and definition.category == "practice":
                used = _reservation_total(db, student_id=student_id, operation_types=("practice_question_generation", "academic_question_generation"))
                if used >= policy.practice_daily_limit:
                    _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                          student_id=student_id, code="AI_PRACTICE_DAILY_LIMIT", message="Your daily Practice allowance has been used.", reset_at=reset_at)

        if definition.category in GENERATION_CATEGORIES:
            household_limit = policy.household_daily_limit if policy else controls.max_ai_requests_per_household_per_day
            if _reservation_total(db, parent_id=parent_id, operation_types=GENERATION_OPERATION_TYPES) >= household_limit:
                _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                      student_id=student_id, code="AI_HOUSEHOLD_DAILY_LIMIT", message="Your household has reached its daily AI allowance.", reset_at=reset_at)

        exposure = definition.maximum_exposure_usd
        household_ceiling = policy.household_cost_ceiling_usd if policy else None
        if household_ceiling is not None and _reserved_spend(db, parent_id) + exposure > household_ceiling:
            _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                  student_id=student_id, code="AI_HOUSEHOLD_COST_LIMIT", message="Your household AI spending ceiling has been reached.", reset_at=reset_at)
        if controls.max_daily_provider_spend_usd is not None and _reserved_spend(db) + exposure > controls.max_daily_provider_spend_usd:
            _deny(db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
                  student_id=student_id, code="AI_GLOBAL_COST_LIMIT", message="AI generation is temporarily unavailable.", reset_at=reset_at, status_code=503)

        row = AIUsageReservation(
            operation_type=operation_type, request_reference=request_reference[:100], parent_id=parent_id,
            student_id=student_id, state="in_progress", request_units=1, reserved_cost_usd=exposure,
            created_at=now, updated_at=now, expires_at=now + timedelta(seconds=config.ai_usage_reservation_timeout_seconds),
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise _error("AI_REQUEST_ALREADY_RESERVED", "This AI request is already being processed.", status_code=409) from None
        db.refresh(row)
        return row


def finalize_ai_operation(
    db: Session, *, reservation_id: int, operation_type: str, request_reference: str,
    parent_id: int, student_id: int | None, metadata: dict[str, Any] | None,
    duration_ms: int | None = None, provider_status: str = "success",
) -> AIUsageEvent:
    event = record_ai_usage(
        db, operation_type=operation_type, request_reference=request_reference, parent_id=parent_id,
        student_id=student_id, metadata=metadata, provider_status=provider_status, duration_ms=duration_ms,
    )
    db.flush()
    reservation = db.get(AIUsageReservation, reservation_id)
    if reservation is None:
        raise RuntimeError("AI usage reservation is unavailable")
    reservation.actual_cost_usd = event.estimated_cost
    reservation.state = "reconciled" if event.estimated_cost is not None else "completed"
    reservation.updated_at = utc_now()
    db.add(AIProviderAttempt(
        reservation_id=reservation.id, usage_event_id=event.id,
        attempt_number=max(int((metadata or {}).get("generation_attempts") or 1), 1),
        model=event.model, provider_request_id=str((metadata or {}).get("provider_request_id"))[:120] if (metadata or {}).get("provider_request_id") else None,
        status=provider_status, input_tokens=event.input_tokens, output_tokens=event.output_tokens,
        cached_input_tokens=event.cached_input_tokens, duration_ms=duration_ms,
        provider_retries=max(int((metadata or {}).get("generation_attempts") or 1) - 1, 0),
        estimated_cost_usd=event.estimated_cost, pricing_version=event.pricing_version,
    ))
    return event


def fail_ai_operation(reservation_id: int, *, provider_called: bool, status: str = "failed") -> None:
    with SessionLocal() as db:
        reservation = db.get(AIUsageReservation, reservation_id)
        if reservation is None or reservation.state not in {"reserved", "in_progress"}:
            return
        reservation.state = "uncertain" if provider_called else "failed"
        reservation.request_units = 0
        if not provider_called:
            reservation.reserved_cost_usd = Decimal("0")
        reservation.updated_at = utc_now()
        db.add(AIProviderAttempt(
            reservation_id=reservation.id, attempt_number=1, status="uncertain" if provider_called else status,
        ))
        db.commit()


def usage_counts(db: Session, *, parent_id: int, student_id: int | None = None) -> dict[str, Any]:
    start, reset_at = daily_window()
    filters = [AIUsageReservation.parent_id == parent_id, AIUsageReservation.created_at >= start]
    if student_id is not None:
        filters.append(AIUsageReservation.student_id == student_id)
    rows = db.execute(
        select(AIUsageReservation.operation_type, func.coalesce(func.sum(AIUsageReservation.request_units), 0))
        .where(*filters, AIUsageReservation.state.in_(COUNTED_STATES))
        .group_by(AIUsageReservation.operation_type)
    ).all()
    result = {operation: int(value) for operation, value in rows}
    result["total"] = sum(result.values())
    result["reset_at"] = reset_at
    return result
