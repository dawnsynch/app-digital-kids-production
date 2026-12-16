from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..admin_schemas import (
    AccountStatusChange,
    AdminAuditPage,
    AdminDashboardOut,
    AdminLearnerItem,
    AdminLearnerPage,
    AdminParentDetail,
    AdminParentItem,
    AdminParentPage,
    AdminSystemHealthOut,
    AIUsagePage,
    SystemSettingsOut,
    SystemSettingsUpdate,
)
from ..config import get_settings
from ..database import get_db
from ..models import (
    AIUsageEvent,
    AIUsageReservation,
    GuardianVerification,
    LearnerHandoff,
    LearnerSession,
    ParentSession,
    SecurityAuditEvent,
    Student,
    SystemSetting,
    User,
)
from ..security import LEARNER_ROLE, PARENT_ROLE, require_system_admin
from ..services.admin_controls import effective_controls, get_or_create_system_settings
from ..services.security_controls import (
    ACADEMIC_PURPOSES,
    active_consent_purposes,
    record_security_event,
    utc_now,
)

router = APIRouter(prefix="/admin", tags=["system admin"])
EXPECTED_SCHEMA_REVISION = "20261204_09"
PERIOD_DAYS = {"today": 0, "7d": 7, "30d": 30}


def _period_start(period: str) -> datetime:
    now = datetime.now(timezone.utc)
    return (
        now.replace(hour=0, minute=0, second=0, microsecond=0)
        if period == "today"
        else now - timedelta(days=PERIOD_DAYS[period])
    )


def _require_confirmed(body: AccountStatusChange) -> None:
    if not body.confirm:
        raise HTTPException(status_code=422, detail="Explicit confirmation is required")


def _revoke_user_sessions(db: Session, user_ids: list[int], reason: str) -> None:
    if not user_ids:
        return
    now = utc_now()
    db.execute(
        update(ParentSession)
        .where(
            ParentSession.parent_id.in_(user_ids), ParentSession.revoked_at.is_(None)
        )
        .values(revoked_at=now, revocation_reason=reason)
    )
    db.execute(
        update(LearnerSession)
        .where(
            LearnerSession.user_id.in_(user_ids), LearnerSession.revoked_at.is_(None)
        )
        .values(revoked_at=now)
    )


def _parent_item(db: Session, parent: User) -> AdminParentItem:
    students = db.scalars(select(Student).where(Student.parent_id == parent.id)).all()
    consented = sum(
        1
        for student in students
        if ACADEMIC_PURPOSES.issubset(active_consent_purposes(db, student.id))
    )
    return AdminParentItem(
        id=parent.id,
        full_name=parent.full_name,
        email=parent.email,
        is_active=parent.is_active,
        suspended_at=parent.suspended_at,
        suspension_reason=parent.suspension_reason,
        status_version=parent.status_version,
        learner_count=len(students),
        consented_learner_count=consented,
        created_at=parent.created_at,
    )


def _learner_item(
    db: Session, student: Student, parent: User | None, learner: User | None
) -> AdminLearnerItem:
    return AdminLearnerItem(
        student_id=student.id,
        learner_user_id=learner.id if learner else None,
        parent_id=student.parent_id,
        parent_name=parent.full_name if parent else None,
        display_name=student.name,
        grade=student.grade,
        is_active=bool(learner and learner.is_active),
        learning_access_enabled=bool(learner and learner.learner_access_enabled),
        suspended_at=learner.suspended_at if learner else None,
        suspension_reason=learner.suspension_reason if learner else None,
        status_version=learner.status_version if learner else 1,
        consent_eligible=ACADEMIC_PURPOSES.issubset(
            active_consent_purposes(db, student.id)
        ),
        created_at=student.created_at,
    )


@router.get("/dashboard", response_model=AdminDashboardOut)
def dashboard(
    period: str = Query(default="7d", pattern="^(today|7d|30d)$"),
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    start = _period_start(period)
    parent_total = (
        db.scalar(select(func.count(User.id)).where(User.role == PARENT_ROLE)) or 0
    )
    parent_active = (
        db.scalar(
            select(func.count(User.id)).where(
                User.role == PARENT_ROLE, User.is_active.is_(True)
            )
        )
        or 0
    )
    learner_total = (
        db.scalar(select(func.count(User.id)).where(User.role == LEARNER_ROLE)) or 0
    )
    learner_active = (
        db.scalar(
            select(func.count(User.id)).where(
                User.role == LEARNER_ROLE, User.is_active.is_(True)
            )
        )
        or 0
    )
    ai_total = (
        db.scalar(
            select(func.count(AIUsageEvent.id)).where(AIUsageEvent.created_at >= start)
        )
        or 0
    )
    ai_success = (
        db.scalar(
            select(func.count(AIUsageEvent.id)).where(
                AIUsageEvent.created_at >= start,
                AIUsageEvent.provider_status == "success",
            )
        )
        or 0
    )
    cost = db.scalar(
        select(func.sum(AIUsageEvent.estimated_cost)).where(
            AIUsageEvent.created_at >= start
        )
    )
    missing_cost = (
        db.scalar(
            select(func.count(AIUsageEvent.id)).where(
                AIUsageEvent.created_at >= start, AIUsageEvent.estimated_cost.is_(None)
            )
        )
        or 0
    )
    recent_events = (
        db.scalar(
            select(func.count(SecurityAuditEvent.id)).where(
                SecurityAuditEvent.created_at >= start
            )
        )
        or 0
    )
    controls = effective_controls(db)
    record_security_event(
        db,
        "admin_dashboard_accessed",
        "success",
        actor_user_id=admin.id,
        target_type="operations",
    )
    db.commit()
    return {
        "period": period,
        "period_start": start,
        "parents_total": parent_total,
        "parents_active": parent_active,
        "parents_suspended": parent_total - parent_active,
        "learners_total": learner_total,
        "learners_active": learner_active,
        "learners_restricted": learner_total - learner_active,
        "ai_requests": ai_total,
        "ai_successful": ai_success,
        "ai_failed": ai_total - ai_success,
        "estimated_cost": cost,
        "cost_currency": "USD" if cost is not None else None,
        "ai_usage_complete": missing_cost == 0,
        "effective_live_ai_enabled": controls.effective_live_ai_enabled,
        "recent_security_events": recent_events,
    }


@router.get("/parents", response_model=AdminParentPage)
def parents(
    search: str | None = Query(default=None, max_length=120),
    cursor: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    status_filter: str | None = Query(
        default=None, alias="status", pattern="^(active|suspended)$"
    ),
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    query = select(User).where(User.role == PARENT_ROLE).order_by(User.id.desc())
    if cursor:
        query = query.where(User.id < cursor)
    if search:
        pattern = f"%{search.strip().lower()}%"
        query = query.where(
            or_(
                func.lower(User.full_name).like(pattern),
                func.lower(User.email).like(pattern),
            )
        )
    if status_filter:
        query = query.where(User.is_active.is_(status_filter == "active"))
    rows = db.scalars(query.limit(limit + 1)).all()
    visible = rows[:limit]
    return {
        "items": [_parent_item(db, item) for item in visible],
        "next_cursor": visible[-1].id if len(rows) > limit else None,
    }


@router.get("/parents/{parent_id}", response_model=AdminParentDetail)
def parent_detail(
    parent_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    parent = db.scalar(
        select(User).where(User.id == parent_id, User.role == PARENT_ROLE)
    )
    if not parent:
        raise HTTPException(status_code=404, detail="Parent account not found")
    base = _parent_item(db, parent).model_dump()
    verification = db.scalar(
        select(GuardianVerification)
        .where(GuardianVerification.parent_id == parent.id)
        .order_by(GuardianVerification.id.desc())
        .limit(1)
    )
    events = db.scalars(
        select(SecurityAuditEvent.event_type)
        .where(
            or_(
                SecurityAuditEvent.parent_id == parent.id,
                SecurityAuditEvent.target_user_id == parent.id,
            )
        )
        .order_by(SecurityAuditEvent.id.desc())
        .limit(10)
    ).all()
    return {
        **base,
        "verification_status": verification.status if verification else None,
        "recent_event_types": list(events),
    }


@router.post("/parents/{parent_id}/suspend", response_model=AdminParentItem)
def suspend_parent(
    parent_id: int,
    body: AccountStatusChange,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    _require_confirmed(body)
    parent = db.scalar(
        select(User).where(User.id == parent_id, User.role == PARENT_ROLE)
    )
    if not parent:
        raise HTTPException(status_code=404, detail="Parent account not found")
    if not parent.is_active:
        raise HTTPException(
            status_code=409, detail="Parent account is already suspended"
        )
    now = utc_now()
    result = db.execute(
        update(User)
        .where(
            User.id == parent.id,
            User.status_version == body.expected_version,
            User.is_active.is_(True),
        )
        .values(
            is_active=False,
            suspended_at=now,
            suspension_reason=body.reason,
            suspension_source="admin",
            suspended_by_user_id=admin.id,
            status_version=User.status_version + 1,
            credential_version=User.credential_version + 1,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Account status changed; reload before retrying"
        )
    learners = db.scalars(
        select(User).where(User.role == LEARNER_ROLE, User.parent_id == parent.id)
    ).all()
    for learner in learners:
        if learner.is_active:
            learner.is_active, learner.suspended_at = False, now
            learner.suspension_reason, learner.suspension_source = (
                "Associated parent account suspended",
                "parent_admin",
            )
            learner.suspended_by_user_id = admin.id
            learner.status_version += 1
            learner.learner_session_version += 1
    _revoke_user_sessions(
        db, [parent.id, *[item.id for item in learners]], "admin_parent_suspension"
    )
    db.execute(
        update(LearnerHandoff)
        .where(
            LearnerHandoff.parent_id == parent.id,
            LearnerHandoff.used_at.is_(None),
            LearnerHandoff.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    record_security_event(
        db,
        "parent_suspended",
        "success",
        actor_user_id=admin.id,
        target_user_id=parent.id,
        target_type="parent",
        metadata={"reason": body.reason, "new_status": "suspended"},
    )
    db.commit()
    db.refresh(parent)
    return _parent_item(db, parent)


@router.post("/parents/{parent_id}/reactivate", response_model=AdminParentItem)
def reactivate_parent(
    parent_id: int,
    body: AccountStatusChange,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    _require_confirmed(body)
    parent = db.scalar(
        select(User).where(User.id == parent_id, User.role == PARENT_ROLE)
    )
    if not parent:
        raise HTTPException(status_code=404, detail="Parent account not found")
    if parent.is_active:
        raise HTTPException(status_code=409, detail="Parent account is already active")
    result = db.execute(
        update(User)
        .where(
            User.id == parent.id,
            User.status_version == body.expected_version,
            User.is_active.is_(False),
        )
        .values(
            is_active=True,
            suspended_at=None,
            suspension_reason=None,
            suspension_source=None,
            suspended_by_user_id=None,
            status_version=User.status_version + 1,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Account status changed; reload before retrying"
        )
    learners = db.scalars(
        select(User).where(
            User.role == LEARNER_ROLE,
            User.parent_id == parent.id,
            User.suspension_source == "parent_admin",
        )
    ).all()
    for learner in learners:
        learner.is_active = True
        learner.suspended_at = learner.suspension_reason = learner.suspension_source = (
            learner.suspended_by_user_id
        ) = None
        learner.status_version += 1
    record_security_event(
        db,
        "parent_reactivated",
        "success",
        actor_user_id=admin.id,
        target_user_id=parent.id,
        target_type="parent",
        metadata={"reason": body.reason, "new_status": "active"},
    )
    db.commit()
    db.refresh(parent)
    return _parent_item(db, parent)


@router.get("/learners", response_model=AdminLearnerPage)
def learners(
    search: str | None = Query(default=None, max_length=120),
    parent_id: int | None = Query(default=None, ge=1),
    cursor: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    query = select(Student).order_by(Student.id.desc())
    if cursor:
        query = query.where(Student.id < cursor)
    if parent_id:
        query = query.where(Student.parent_id == parent_id)
    if search:
        query = query.where(
            func.lower(Student.name).like(f"%{search.strip().lower()}%")
        )
    rows = db.scalars(query.limit(limit + 1)).all()
    visible = rows[:limit]
    items = []
    for student in visible:
        parent = db.get(User, student.parent_id) if student.parent_id else None
        learner = db.scalar(
            select(User).where(User.student_id == student.id, User.role == LEARNER_ROLE)
        )
        items.append(_learner_item(db, student, parent, learner))
    return {
        "items": items,
        "next_cursor": visible[-1].id if len(rows) > limit else None,
    }


@router.get("/learners/{student_id}", response_model=AdminLearnerItem)
def learner_detail(
    student_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Learner not found")
    parent = db.get(User, student.parent_id) if student.parent_id else None
    learner = db.scalar(
        select(User).where(User.student_id == student.id, User.role == LEARNER_ROLE)
    )
    return _learner_item(db, student, parent, learner)


@router.post("/learners/{student_id}/suspend", response_model=AdminLearnerItem)
def suspend_learner(
    student_id: int,
    body: AccountStatusChange,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    _require_confirmed(body)
    student = db.get(Student, student_id)
    learner = (
        db.scalar(
            select(User).where(User.student_id == student_id, User.role == LEARNER_ROLE)
        )
        if student
        else None
    )
    if not student or not learner:
        raise HTTPException(status_code=404, detail="Learner account not found")
    if not learner.is_active:
        raise HTTPException(
            status_code=409, detail="Learner account is already restricted"
        )
    if learner.status_version != body.expected_version:
        raise HTTPException(
            status_code=409, detail="Account status changed; reload before retrying"
        )
    learner.is_active, learner.suspended_at = False, utc_now()
    learner.suspension_reason, learner.suspension_source = body.reason, "admin"
    learner.suspended_by_user_id = admin.id
    learner.status_version += 1
    learner.learner_session_version += 1
    _revoke_user_sessions(db, [learner.id], "admin_learner_suspension")
    record_security_event(
        db,
        "learner_suspended",
        "success",
        actor_user_id=admin.id,
        target_user_id=learner.id,
        target_type="learner",
        student_id=student.id,
        metadata={"reason": body.reason, "new_status": "suspended"},
    )
    db.commit()
    return _learner_item(
        db,
        student,
        db.get(User, student.parent_id) if student.parent_id else None,
        learner,
    )


@router.post("/learners/{student_id}/reactivate", response_model=AdminLearnerItem)
def reactivate_learner(
    student_id: int,
    body: AccountStatusChange,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    _require_confirmed(body)
    student = db.get(Student, student_id)
    learner = (
        db.scalar(
            select(User).where(User.student_id == student_id, User.role == LEARNER_ROLE)
        )
        if student
        else None
    )
    if not student or not learner:
        raise HTTPException(status_code=404, detail="Learner account not found")
    parent = db.get(User, student.parent_id) if student.parent_id else None
    if not parent or not parent.is_active:
        raise HTTPException(
            status_code=409, detail="Associated parent account must be active first"
        )
    if learner.is_active:
        raise HTTPException(status_code=409, detail="Learner account is already active")
    if learner.status_version != body.expected_version:
        raise HTTPException(
            status_code=409, detail="Account status changed; reload before retrying"
        )
    learner.is_active = True
    learner.suspended_at = learner.suspension_reason = learner.suspension_source = (
        learner.suspended_by_user_id
    ) = None
    learner.status_version += 1
    record_security_event(
        db,
        "learner_reactivated",
        "success",
        actor_user_id=admin.id,
        target_user_id=learner.id,
        target_type="learner",
        student_id=student.id,
        metadata={"reason": body.reason, "new_status": "active"},
    )
    db.commit()
    return _learner_item(db, student, parent, learner)


def _settings_out(db: Session, row: SystemSetting) -> dict:
    config, controls = get_settings(), effective_controls(db)
    return {
        "version": row.version,
        "deployment_live_ai_enabled": config.live_ai_processing_enabled,
        "runtime_live_ai_enabled": row.runtime_live_ai_enabled,
        "effective_live_ai_enabled": controls.effective_live_ai_enabled,
        "allowed_openai_models": sorted(controls.allowed_models),
        "deployment_allowed_openai_models": sorted(
            {
                item.strip()
                for item in config.allowed_openai_models.split(",")
                if item.strip()
            }
        ),
        "max_ai_requests_per_learner_per_day": row.max_ai_requests_per_learner_per_day,
        "max_ai_requests_per_household_per_day": row.max_ai_requests_per_household_per_day,
        "max_questions_per_request": row.max_questions_per_request,
        "max_marking_requests_per_hour": row.max_marking_requests_per_hour,
        "max_daily_provider_spend_usd": row.max_daily_provider_spend_usd,
        "academic_ai_enabled": row.academic_ai_enabled,
        "bible_ai_enabled": row.bible_ai_enabled,
        "learner_practice_enabled": row.learner_practice_enabled,
        "parent_assignment_generation_enabled": row.parent_assignment_generation_enabled,
        "ai_marking_enabled": row.ai_marking_enabled,
        "pricing_version": row.pricing_version,
        "pricing_currency": row.pricing_currency,
        "input_cost_per_million": row.input_cost_per_million,
        "cached_input_cost_per_million": row.cached_input_cost_per_million,
        "output_cost_per_million": row.output_cost_per_million,
        "updated_at": row.updated_at,
    }


@router.get("/settings", response_model=SystemSettingsOut)
def settings_get(
    db: Session = Depends(get_db), admin: User = Depends(require_system_admin)
):
    row = get_or_create_system_settings(db)
    db.commit()
    return _settings_out(db, row)


@router.patch("/settings", response_model=SystemSettingsOut)
def settings_update(
    body: SystemSettingsUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    config, row = get_settings(), get_or_create_system_settings(db)
    if row.version != body.expected_version:
        raise HTTPException(
            status_code=409, detail="Settings changed; reload before retrying"
        )
    changes = body.model_dump(
        exclude={"expected_version", "reason", "confirm_sensitive_change"},
        exclude_unset=True,
    )
    if not changes:
        raise HTTPException(status_code=422, detail="At least one setting must change")
    sensitive = {
        "runtime_live_ai_enabled",
        "allowed_openai_models",
        "max_daily_provider_spend_usd",
        "academic_ai_enabled",
        "bible_ai_enabled",
        "parent_assignment_generation_enabled",
        "ai_marking_enabled",
        "pricing_version",
        "input_cost_per_million",
        "cached_input_cost_per_million",
        "output_cost_per_million",
    }
    increases = {
        name
        for name in (
            "max_ai_requests_per_learner_per_day",
            "max_ai_requests_per_household_per_day",
            "max_questions_per_request",
            "max_marking_requests_per_hour",
        )
        if name in changes and changes[name] > getattr(row, name)
    }
    if (sensitive & changes.keys() or increases) and not body.confirm_sensitive_change:
        raise HTTPException(
            status_code=422,
            detail="Sensitive settings changes require explicit confirmation",
        )
    if changes.get("runtime_live_ai_enabled") and not config.live_ai_processing_enabled:
        raise HTTPException(
            status_code=409, detail="Deployment configuration disables live AI"
        )
    if "allowed_openai_models" in changes:
        requested = {
            item.strip()
            for item in changes.pop("allowed_openai_models")
            if item.strip()
        }
        deployment = {
            item.strip()
            for item in config.allowed_openai_models.split(",")
            if item.strip()
        }
        if not requested or not requested.issubset(deployment):
            raise HTTPException(
                status_code=422,
                detail="Models must be a non-empty subset of the deployment allowlist",
            )
        changes["allowed_openai_models"] = ",".join(sorted(requested))
    previous_values = {name: str(getattr(row, name)) for name in changes}
    for name, value in changes.items():
        setattr(row, name, value)
    row.version += 1
    row.updated_at, row.updated_by_user_id, row.change_reason = (
        utc_now(),
        admin.id,
        body.reason,
    )
    record_security_event(
        db,
        "system_settings_changed",
        "success",
        actor_user_id=admin.id,
        target_type="system_settings",
        metadata={
            "reason": body.reason,
            "setting_names": ",".join(sorted(changes)),
            "version": row.version,
            "previous_values": json.dumps(previous_values, sort_keys=True),
            "new_values": json.dumps(
                {name: str(getattr(row, name)) for name in changes}, sort_keys=True
            ),
        },
    )
    db.commit()
    db.refresh(row)
    return _settings_out(db, row)


@router.get("/ai-usage", response_model=AIUsagePage)
def ai_usage(
    cursor: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    operation: str | None = Query(default=None, max_length=60),
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    filters = [AIUsageEvent.operation_type == operation] if operation else []
    query = select(AIUsageEvent).where(*filters).order_by(AIUsageEvent.id.desc())
    if cursor:
        query = query.where(AIUsageEvent.id < cursor)
    rows = db.scalars(query.limit(limit + 1)).all()
    visible = rows[:limit]
    total = db.scalar(select(func.count(AIUsageEvent.id)).where(*filters)) or 0
    successful = (
        db.scalar(
            select(func.count(AIUsageEvent.id)).where(
                *filters, AIUsageEvent.provider_status == "success"
            )
        )
        or 0
    )
    input_tokens = db.scalar(
        select(func.sum(AIUsageEvent.input_tokens)).where(*filters)
    )
    output_tokens = db.scalar(
        select(func.sum(AIUsageEvent.output_tokens)).where(*filters)
    )
    cost = db.scalar(select(func.sum(AIUsageEvent.estimated_cost)).where(*filters))
    incomplete = (
        db.scalar(
            select(func.count(AIUsageEvent.id)).where(
                *filters,
                or_(
                    AIUsageEvent.input_tokens.is_(None),
                    AIUsageEvent.output_tokens.is_(None),
                    AIUsageEvent.estimated_cost.is_(None),
                ),
            )
        )
        or 0
    )

    def breakdown(column):
        rows = db.execute(
            select(
                column,
                func.count(AIUsageEvent.id),
                func.sum(AIUsageEvent.input_tokens),
                func.sum(AIUsageEvent.output_tokens),
                func.sum(AIUsageEvent.estimated_cost),
                func.count(AIUsageEvent.id).filter(
                    AIUsageEvent.estimated_cost.is_(None)
                ),
            )
            .where(*filters)
            .group_by(column)
            .order_by(func.count(AIUsageEvent.id).desc())
            .limit(20)
        ).all()
        return [
            {
                "key": key if key is not None else "unavailable",
                "requests": count,
                "input_tokens": inputs,
                "output_tokens": outputs,
                "estimated_cost": row_cost,
                "cost_complete": missing == 0,
            }
            for key, count, inputs, outputs, row_cost, missing in rows
        ]

    household_rows = db.execute(
        select(
            AIUsageEvent.parent_id,
            func.count(AIUsageEvent.id),
            func.sum(AIUsageEvent.estimated_cost),
            func.count(AIUsageEvent.id).filter(AIUsageEvent.estimated_cost.is_(None)),
        )
        .where(*filters, AIUsageEvent.parent_id.is_not(None))
        .group_by(AIUsageEvent.parent_id)
        .order_by(func.sum(AIUsageEvent.estimated_cost).desc())
        .limit(10)
    ).all()
    learner_rows = db.execute(
        select(
            AIUsageEvent.student_id,
            func.count(AIUsageEvent.id),
            func.sum(AIUsageEvent.estimated_cost),
            func.count(AIUsageEvent.id).filter(AIUsageEvent.estimated_cost.is_(None)),
        )
        .where(*filters, AIUsageEvent.student_id.is_not(None))
        .group_by(AIUsageEvent.student_id)
        .order_by(func.count(AIUsageEvent.id).desc())
        .limit(20)
    ).all()
    quota_denials = db.scalar(
        select(func.count(AIUsageReservation.id)).where(AIUsageReservation.state == "denied")
    ) or 0
    items = [
        {
            "id": item.id,
            "operation_type": item.operation_type,
            "request_reference": item.request_reference,
            "household_reference": item.parent_id,
            "learner_reference": item.student_id,
            "model": item.model,
            "prompt_version": item.prompt_version,
            "provider_status": item.provider_status,
            "input_tokens": item.input_tokens,
            "output_tokens": item.output_tokens,
            "cached_input_tokens": item.cached_input_tokens,
            "provider_attempts": item.provider_attempts,
            "duration_ms": item.duration_ms,
            "estimated_cost": item.estimated_cost,
            "pricing_version": item.pricing_version,
            "currency": item.currency,
            "created_at": item.created_at,
        }
        for item in visible
    ]
    return {
        "items": items,
        "next_cursor": visible[-1].id if len(rows) > limit else None,
        "total_requests": total,
        "successful_requests": successful,
        "failed_requests": total - successful,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost": cost,
        "usage_complete": incomplete == 0,
        "by_operation": breakdown(AIUsageEvent.operation_type),
        "by_model": breakdown(AIUsageEvent.model),
        "highest_consuming_households": [
            {
                "household_reference": parent_id,
                "requests": count,
                "estimated_cost": row_cost,
                "cost_complete": missing == 0,
            }
            for parent_id, count, row_cost, missing in household_rows
        ],
        "quota_denials": quota_denials,
        "by_learner": [
            {
                "learner_reference": student_id,
                "requests": count,
                "estimated_cost": row_cost,
                "cost_complete": missing == 0,
            }
            for student_id, count, row_cost, missing in learner_rows
        ],
    }


@router.get("/audit", response_model=AdminAuditPage)
def audit(
    cursor: int | None = Query(default=None, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    event_type: str | None = Query(default=None, max_length=80),
    outcome: str | None = Query(default=None, max_length=20),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_system_admin),
):
    query = select(SecurityAuditEvent).order_by(SecurityAuditEvent.id.desc())
    if cursor:
        query = query.where(SecurityAuditEvent.id < cursor)
    if event_type:
        query = query.where(SecurityAuditEvent.event_type == event_type)
    if outcome:
        query = query.where(SecurityAuditEvent.outcome == outcome)
    if date_from:
        query = query.where(SecurityAuditEvent.created_at >= date_from)
    if date_to:
        query = query.where(SecurityAuditEvent.created_at <= date_to)
    rows = db.scalars(query.limit(limit + 1)).all()
    visible = rows[:limit]
    items = []
    for item in visible:
        metadata = json.loads(item.metadata_json or "{}")
        description = item.event_type.replace("_", " ")
        if metadata.get("reason"):
            description = f"{description}: {str(metadata['reason'])[:120]}"
        items.append(
            {
                "id": item.id,
                "event_type": item.event_type,
                "outcome": item.outcome,
                "actor_reference": item.actor_user_id,
                "target_reference": item.target_user_id,
                "target_type": item.target_type,
                "description": description,
                "created_at": item.created_at,
            }
        )
    return {
        "items": items,
        "next_cursor": visible[-1].id if len(rows) > limit else None,
    }


@router.get("/system/health", response_model=AdminSystemHealthOut)
def system_health(
    db: Session = Depends(get_db), admin: User = Depends(require_system_admin)
):
    warnings = []
    try:
        database_ok = db.scalar(select(func.count(User.id))) is not None
    except SQLAlchemyError:
        db.rollback()
        database_ok = False
    try:
        revision = (
            db.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none()
            or "unknown"
        )
    except SQLAlchemyError:
        db.rollback()
        revision = "unknown"
    controls = effective_controls(db)
    recent = datetime.now(timezone.utc) - timedelta(hours=24)
    failures = (
        db.scalar(
            select(func.count(AIUsageEvent.id)).where(
                AIUsageEvent.created_at >= recent,
                AIUsageEvent.provider_status != "success",
            )
        )
        or 0
    )
    if revision != EXPECTED_SCHEMA_REVISION:
        warnings.append("Database schema does not match the application head.")
    if not get_settings().admin_mfa_enforced:
        warnings.append(
            "Administrative MFA is not configured; production access must remain disabled."
        )
    if not controls.effective_live_ai_enabled:
        warnings.append("Live AI processing is disabled by the effective kill switch.")
    status = (
        "healthy"
        if database_ok and revision == EXPECTED_SCHEMA_REVISION
        else "degraded"
        if database_ok
        else "unavailable"
    )
    return {
        "status": status,
        "api": "healthy",
        "database": "healthy" if database_ok else "unavailable",
        "schema_revision": revision,
        "expected_schema_revision": EXPECTED_SCHEMA_REVISION,
        "schema_current": revision == EXPECTED_SCHEMA_REVISION,
        "ai_provider": "enabled" if controls.effective_live_ai_enabled else "disabled",
        "effective_live_ai_enabled": controls.effective_live_ai_enabled,
        "recent_ai_failures": failures,
        "admin_mfa": "enforced"
        if get_settings().admin_mfa_enforced
        else "required_before_production",
        "warnings": warnings,
    }


@router.get("/summary")
def admin_summary(
    db: Session = Depends(get_db), admin: User = Depends(require_system_admin)
):
    return dashboard("7d", db, admin)


@router.get("/students")
def admin_students(
    db: Session = Depends(get_db), admin: User = Depends(require_system_admin)
):
    return learners(None, None, None, 20, db, admin)
