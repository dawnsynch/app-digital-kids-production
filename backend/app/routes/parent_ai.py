from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from ..ai_governance_schemas import (
    HouseholdAISettingsOut,
    HouseholdAISettingsUpdate,
    LearnerAIAllowanceOut,
    LearnerAISettingsOut,
    LearnerAISettingsUpdate,
    ParentAISettingsOut,
    ParentAIUsageOut,
)
from ..database import get_db
from ..models import (
    AIUsageEvent,
    AIUsageReservation,
    HouseholdAISetting,
    LearnerAISetting,
    Student,
    User,
    utc_now,
)
from ..security import require_learner, require_parent
from ..services.admin_controls import effective_controls
from ..services.ai_governance import (
    GENERATION_OPERATION_TYPES,
    daily_window,
    get_or_create_household_settings,
    get_or_create_learner_settings,
    learner_defaults,
    resolve_effective_policy,
    usage_counts,
)
from ..services.security_controls import record_security_event

router = APIRouter(tags=["parent AI controls"])


def _owned_student(db: Session, parent_id: int, student_id: int) -> Student:
    student = db.scalar(select(Student).where(Student.id == student_id, Student.parent_id == parent_id))
    if student is None:
        raise HTTPException(status_code=404, detail="Learner not found")
    return student


def _allowance_usage(db: Session, parent_id: int, student_id: int, policy) -> dict:
    learner = usage_counts(db, parent_id=parent_id, student_id=student_id)
    household = usage_counts(db, parent_id=parent_id)
    lessons = sum(learner.get(name, 0) for name in ("academic_lesson_generation", "bible_lesson_generation"))
    practice = sum(learner.get(name, 0) for name in ("practice_question_generation", "academic_question_generation"))
    learner_generation = sum(learner.get(name, 0) for name in GENERATION_OPERATION_TYPES)
    household_generation = sum(household.get(name, 0) for name in GENERATION_OPERATION_TYPES)
    return {
        "total_used": learner_generation, "lessons_used": lessons, "practice_used": practice,
        "household_used": household_generation,
        "learner_remaining": max(policy.learner_daily_limit - learner_generation, 0),
        "lesson_remaining": max(policy.academic_lesson_daily_limit - lessons, 0),
        "practice_remaining": max(policy.practice_daily_limit - practice, 0),
        "household_remaining": max(policy.household_daily_limit - household_generation, 0),
        "reset_at": policy.reset_at,
    }


def _learner_out(db: Session, parent_id: int, student: Student, row: LearnerAISetting) -> dict:
    policy = resolve_effective_policy(db, parent_id, student.id)
    return {
        "student_id": student.id, "learner_name": student.name, "grade": student.grade,
        "version": row.version,
        "daily_academic_lesson_limit": row.daily_academic_lesson_limit,
        "daily_practice_limit": row.daily_practice_limit,
        "max_practice_questions": row.max_practice_questions,
        "allow_self_directed_generation": row.allow_self_directed_generation,
        "allow_bible_generation": row.allow_bible_generation,
        "effective": policy.__dict__, "usage": _allowance_usage(db, parent_id, student.id, policy),
    }


def _household_out(db: Session, row: HouseholdAISetting) -> dict:
    controls = effective_controls(db)
    effective_cost = row.daily_cost_ceiling_usd
    if effective_cost is not None and controls.max_daily_provider_spend_usd is not None:
        effective_cost = min(effective_cost, controls.max_daily_provider_spend_usd)
    return {
        "version": row.version,
        "daily_generation_limit": row.daily_generation_limit,
        "daily_cost_ceiling_usd": row.daily_cost_ceiling_usd,
        "effective_daily_generation_limit": min(row.daily_generation_limit, controls.max_ai_requests_per_household_per_day),
        "effective_cost_ceiling_usd": effective_cost,
        "platform_daily_generation_maximum": controls.max_ai_requests_per_household_per_day,
        "platform_daily_spend_ceiling_usd": controls.max_daily_provider_spend_usd,
    }


@router.get("/parent/ai/settings", response_model=ParentAISettingsOut)
def parent_ai_settings(response: Response, db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    response.headers["Cache-Control"] = "no-store"
    controls = effective_controls(db)
    household = get_or_create_household_settings(db, parent.id, controls)
    students = db.scalars(select(Student).where(Student.parent_id == parent.id).order_by(Student.created_at, Student.id)).all()
    learner_rows = [get_or_create_learner_settings(db, parent.id, student.id, controls) for student in students]
    db.commit()
    return {"household": _household_out(db, household), "learners": [_learner_out(db, parent.id, student, row) for student, row in zip(students, learner_rows, strict=True)]}


@router.patch("/parent/ai/settings/household", response_model=HouseholdAISettingsOut)
def update_household_ai_settings(body: HouseholdAISettingsUpdate, db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    controls = effective_controls(db)
    row = get_or_create_household_settings(db, parent.id, controls)
    if body.daily_generation_limit > controls.max_ai_requests_per_household_per_day:
        raise HTTPException(status_code=422, detail="Your limit cannot exceed the platform maximum")
    if controls.max_daily_provider_spend_usd is not None and (
        body.daily_cost_ceiling_usd is None or body.daily_cost_ceiling_usd > controls.max_daily_provider_spend_usd
    ):
        raise HTTPException(status_code=422, detail="The household cost ceiling cannot exceed or disable the platform ceiling")
    changed = db.execute(
        update(HouseholdAISetting).where(HouseholdAISetting.id == row.id, HouseholdAISetting.version == body.expected_version)
        .values(daily_generation_limit=body.daily_generation_limit, daily_cost_ceiling_usd=body.daily_cost_ceiling_usd,
                version=row.version + 1, updated_at=utc_now()).execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Settings changed; reload before retrying")
    record_security_event(db, "household_ai_settings_changed", "success", parent_id=parent.id, actor_user_id=parent.id,
                          target_type="household_ai_settings", metadata={"reason": body.reason, "setting_names": "daily_generation_limit,daily_cost_ceiling_usd"})
    db.commit()
    return _household_out(db, db.get(HouseholdAISetting, row.id))


@router.patch("/parent/ai/settings/learners/{student_id}", response_model=LearnerAISettingsOut)
def update_learner_ai_settings(student_id: int, body: LearnerAISettingsUpdate, db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    student = _owned_student(db, parent.id, student_id)
    controls = effective_controls(db)
    row = get_or_create_learner_settings(db, parent.id, student.id, controls)
    if body.daily_academic_lesson_limit > controls.max_ai_requests_per_learner_per_day or body.daily_practice_limit > controls.max_ai_requests_per_learner_per_day:
        raise HTTPException(status_code=422, detail="A learner limit cannot exceed the platform maximum")
    if body.max_practice_questions > controls.max_questions_per_request:
        raise HTTPException(status_code=422, detail="Maximum Practice questions cannot exceed the platform maximum")
    values = body.model_dump(exclude={"expected_version", "reason"})
    values.update(version=row.version + 1, updated_at=utc_now())
    changed = db.execute(update(LearnerAISetting).where(LearnerAISetting.id == row.id, LearnerAISetting.version == body.expected_version)
                         .values(**values).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Settings changed; reload before retrying")
    record_security_event(db, "learner_ai_settings_changed", "success", parent_id=parent.id, student_id=student.id,
                          actor_user_id=parent.id, target_type="learner_ai_settings",
                          metadata={"reason": body.reason, "setting_names": ",".join(sorted(values.keys() - {"version", "updated_at"}))})
    db.commit()
    return _learner_out(db, parent.id, student, db.get(LearnerAISetting, row.id))


@router.post("/parent/ai/settings/learners/{student_id}/reset", response_model=LearnerAISettingsOut)
def reset_learner_ai_settings(student_id: int, expected_version: int = Query(ge=1), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    student = _owned_student(db, parent.id, student_id)
    controls = effective_controls(db)
    row = get_or_create_learner_settings(db, parent.id, student.id, controls)
    changed = db.execute(update(LearnerAISetting).where(LearnerAISetting.id == row.id, LearnerAISetting.version == expected_version)
                         .values(**learner_defaults(controls), version=row.version + 1, updated_at=utc_now()).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Settings changed; reload before retrying")
    record_security_event(db, "learner_ai_settings_reset", "success", parent_id=parent.id, student_id=student.id,
                          actor_user_id=parent.id, target_type="learner_ai_settings", metadata={"reason": "Reset to current platform defaults"})
    db.commit()
    return _learner_out(db, parent.id, student, db.get(LearnerAISetting, row.id))


@router.get("/parent/ai/usage", response_model=ParentAIUsageOut)
def parent_ai_usage(
    period: Literal["today", "7d", "30d"] = "today", cursor: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=50), db: Session = Depends(get_db), parent: User = Depends(require_parent),
):
    today, _ = daily_window()
    start = today if period == "today" else datetime.now(timezone.utc) - timedelta(days=7 if period == "7d" else 30)
    filters = [AIUsageEvent.parent_id == parent.id, AIUsageEvent.created_at >= start]
    history_query = select(AIUsageEvent).where(*filters).order_by(AIUsageEvent.id.desc())
    if cursor:
        history_query = history_query.where(AIUsageEvent.id < cursor)
    rows = db.scalars(history_query.limit(limit + 1)).all()
    visible = rows[:limit]
    total = int(db.scalar(select(func.count(AIUsageEvent.id)).where(*filters)) or 0)
    today_total = int(db.scalar(select(func.count(AIUsageEvent.id)).where(AIUsageEvent.parent_id == parent.id, AIUsageEvent.created_at >= today)) or 0)
    cost = db.scalar(select(func.sum(AIUsageEvent.estimated_cost)).where(*filters))
    incomplete = int(db.scalar(select(func.count(AIUsageEvent.id)).where(*filters, AIUsageEvent.estimated_cost.is_(None))) or 0)
    learners = db.execute(
        select(Student.id, Student.name, func.count(AIUsageEvent.id), func.sum(AIUsageEvent.estimated_cost),
               func.sum(case((AIUsageEvent.estimated_cost.is_(None), 1), else_=0)))
        .join(AIUsageEvent, AIUsageEvent.student_id == Student.id)
        .where(*filters, Student.parent_id == parent.id).group_by(Student.id, Student.name).order_by(Student.name)
    ).all()
    operations = db.execute(
        select(AIUsageEvent.operation_type, func.count(AIUsageEvent.id), func.sum(AIUsageEvent.estimated_cost),
               func.sum(case((AIUsageEvent.estimated_cost.is_(None), 1), else_=0)))
        .where(*filters).group_by(AIUsageEvent.operation_type).order_by(func.count(AIUsageEvent.id).desc())
    ).all()
    denials = int(db.scalar(select(func.count(AIUsageReservation.id)).where(
        AIUsageReservation.parent_id == parent.id, AIUsageReservation.created_at >= today, AIUsageReservation.state == "denied")) or 0)
    return {
        "period": period, "period_start": start, "requests": total, "requests_today": today_total,
        "estimated_cost_usd": cost, "cost_complete": incomplete == 0, "quota_denials_today": denials,
        "by_learner": [{"student_id": sid, "learner_name": name, "requests": count, "estimated_cost_usd": amount,
                        "cost_complete": missing == 0} for sid, name, count, amount, missing in learners],
        "by_operation": [{"operation_type": operation, "requests": count, "estimated_cost_usd": amount,
                          "cost_complete": missing == 0} for operation, count, amount, missing in operations],
        "recent": [{"id": item.id, "operation_type": item.operation_type, "learner_reference": item.student_id,
                    "provider_status": item.provider_status, "input_tokens": item.input_tokens, "output_tokens": item.output_tokens,
                    "cached_input_tokens": item.cached_input_tokens, "estimated_cost_usd": item.estimated_cost,
                    "cost_available": item.estimated_cost is not None, "created_at": item.created_at} for item in visible],
        "next_cursor": visible[-1].id if len(rows) > limit and visible else None,
    }


@router.get("/learner/ai/allowance", response_model=LearnerAIAllowanceOut)
def learner_ai_allowance(db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    student = db.get(Student, learner.student_id or 0)
    if student is None or student.parent_id is None:
        raise HTTPException(status_code=403, detail="Learner profile is unavailable")
    policy = resolve_effective_policy(db, student.parent_id, student.id)
    db.commit()
    return {"student_id": student.id, "effective": policy.__dict__, "usage": _allowance_usage(db, student.parent_id, student.id, policy)}
