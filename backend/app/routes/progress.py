from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..access import ensure_student_access
from ..database import get_db
from ..models import AssessmentAttempt, Student, User
from ..schemas import ActivityPage, AssessmentHistoryPage, PerformanceGroupResponse, PerformanceTrendResponse, ProgressAnalyticsSummary, ProgressSummary
from ..security import get_current_user, require_learner, require_parent
from ..services.progress_analytics import (
    MIN_CLASSIFICATION_SAMPLE, PRACTICE_THRESHOLD, STABLE_DELTA, EligibleAssessment, ProgressFilters,
    grouped, history_item, load_analytics, page, scope_payload, utc_datetime,
)

router = APIRouter(prefix="/progress", tags=["progress"])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _learner_id(learner: User) -> int:
    if learner.student_id is None:
        raise HTTPException(status_code=401, detail="Invalid learner session")
    return learner.student_id


def _owned_learner(db: Session, parent: User, student_id: int) -> Student:
    learner = db.scalar(select(Student).where(Student.id == student_id, Student.parent_id == parent.id))
    if not learner:
        raise HTTPException(status_code=404, detail="Learner not found")
    return learner


def _common_filters(
    released_from: datetime | None = Query(default=None),
    released_to: datetime | None = Query(default=None),
    subject: str | None = Query(default=None, min_length=1, max_length=120),
    strand: str | None = Query(default=None, min_length=1, max_length=200),
    grade: int | None = Query(default=None, ge=5, le=7),
    term: int | None = Query(default=None, ge=1, le=3),
) -> ProgressFilters:
    return ProgressFilters(released_from, released_to, subject, strand, grade, term)


def _summary(db: Session, student_id: int, filters: ProgressFilters) -> dict:
    items, quality = load_analytics(db, student_id, filters)
    subject_groups = grouped(items, "subject")
    strand_groups = grouped(items, "strand")
    practice_areas = []
    for dimension, groups in (("subject", subject_groups), ("strand", strand_groups)):
        for group in groups:
            if group["assessment_count"] >= MIN_CLASSIFICATION_SAMPLE and group["average_percentage"] < PRACTICE_THRESHOLD:
                practice_areas.append({
                    "dimension": dimension, "subject": group["subject"], "strand": group["strand"],
                    "average_percentage": group["average_percentage"], "assessment_count": group["assessment_count"],
                    "latest_percentage": group["latest_percentage"], "last_released_at": group["last_released_at"],
                    "reason": "average_below_threshold",
                })
    practice_areas.sort(key=lambda item: (item["average_percentage"], -item["last_released_at"].timestamp()))
    all_groups = strand_groups or subject_groups
    has_evidence = any(group["assessment_count"] >= MIN_CLASSIFICATION_SAMPLE for group in all_groups)
    practice_status = "available" if practice_areas else ("no_qualifying_areas" if has_evidence else "insufficient_data")
    return {
        "scope": scope_payload(student_id, filters), "completed_assessments": len(items),
        "average_percentage": round(sum(item.percentage for item in items) / len(items), 2) if items else None,
        "latest_percentage": round(items[0].percentage, 2) if items else None,
        "last_released_at": utc_datetime(items[0].attempt.released_at) if items else None,
        "practice_areas": practice_areas, "practice_areas_status": practice_status, "data_quality": quality,
    }


def _history(db: Session, student_id: int, filters: ProgressFilters, cursor: str | None, limit: int) -> dict:
    items, _ = load_analytics(db, student_id, filters)
    visible, next_cursor = page(items, cursor, limit)
    return {"items": [history_item(item) for item in visible], "next_cursor": next_cursor}


def _groups(db: Session, student_id: int, filters: ProgressFilters, dimension: Literal["subject", "strand"]) -> dict:
    items, quality = load_analytics(db, student_id, filters)
    return {"scope": scope_payload(student_id, filters), "items": grouped(items, dimension), "data_quality": quality}


def _trend(db: Session, student_id: int, filters: ProgressFilters, dimension: Literal["subject", "strand"], key: str, window_size: int) -> dict:
    if dimension == "subject":
        filters = ProgressFilters(filters.released_from, filters.released_to, key, None, filters.grade, filters.term)
    else:
        if not filters.subject:
            raise HTTPException(status_code=422, detail="subject is required for a strand trend")
        filters = ProgressFilters(filters.released_from, filters.released_to, filters.subject, key, filters.grade, filters.term)
    items, _ = load_analytics(db, student_id, filters)
    selected = list(reversed(items[:window_size]))
    if len(selected) % 2:
        selected = selected[1:]
    payload = {
        "scope": scope_payload(student_id, filters), "status": "insufficient_data", "dimension": dimension,
        "key": key, "earlier": None, "later": None, "delta_percentage_points": None,
        "direction": None, "points": [history_item(item) for item in selected],
    }
    if len(selected) < 4:
        return payload
    midpoint = len(selected) // 2
    earlier_items, later_items = selected[:midpoint], selected[midpoint:]
    earlier_avg = sum(item.percentage for item in earlier_items) / len(earlier_items)
    later_avg = sum(item.percentage for item in later_items) / len(later_items)
    delta = later_avg - earlier_avg

    def window(values: list[EligibleAssessment]) -> dict:
        return {
            "average_percentage": round(sum(item.percentage for item in values) / len(values), 2),
            "assessment_count": len(values), "released_from": utc_datetime(values[0].attempt.released_at),
            "released_to": utc_datetime(values[-1].attempt.released_at),
        }

    payload.update({
        "status": "available", "earlier": window(earlier_items), "later": window(later_items),
        "delta_percentage_points": round(delta, 2),
        "direction": "stable" if abs(delta) <= STABLE_DELTA else ("improving" if delta > 0 else "declining"),
    })
    return payload


def _activity(db: Session, student_id: int, filters: ProgressFilters, cursor: str | None, limit: int) -> dict:
    items, _ = load_analytics(db, student_id, filters)
    visible, next_cursor = page(items, cursor, limit)
    return {
        "items": [{
            "kind": "assessment_released", "occurred_at": utc_datetime(item.attempt.released_at),
            "assessment_id": item.attempt.id, "subject": item.attempt.subject,
            "strand": item.attempt.topic, "percentage": round(item.percentage, 2),
        } for item in visible], "next_cursor": next_cursor,
    }


@router.get("/learner/summary", response_model=ProgressAnalyticsSummary)
def learner_summary(response: Response, filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    _no_store(response)
    return _summary(db, _learner_id(learner), filters)


@router.get("/learner/assessments", response_model=AssessmentHistoryPage)
def learner_history(response: Response, cursor: str | None = None, limit: int = Query(20, ge=1, le=100), filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    _no_store(response)
    return _history(db, _learner_id(learner), filters, cursor, limit)


@router.get("/learner/subjects", response_model=PerformanceGroupResponse)
def learner_subjects(response: Response, filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    _no_store(response)
    return _groups(db, _learner_id(learner), filters, "subject")


@router.get("/learner/strands", response_model=PerformanceGroupResponse)
def learner_strands(response: Response, filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    _no_store(response)
    return _groups(db, _learner_id(learner), filters, "strand")


@router.get("/learner/trend", response_model=PerformanceTrendResponse)
def learner_trend(response: Response, dimension: Literal["subject", "strand"], key: str = Query(min_length=1, max_length=200), window_size: int = Query(10, ge=4, le=20), filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    _no_store(response)
    return _trend(db, _learner_id(learner), filters, dimension, key, window_size)


@router.get("/learner/activity", response_model=ActivityPage)
def learner_activity(response: Response, kind: Literal["assessment_released"] = "assessment_released", cursor: str | None = None, limit: int = Query(20, ge=1, le=100), filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), learner: User = Depends(require_learner)):
    _no_store(response)
    return _activity(db, _learner_id(learner), filters, cursor, limit)


@router.get("/parent/learners/{student_id}/summary", response_model=ProgressAnalyticsSummary)
def parent_summary(student_id: int, response: Response, filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    _no_store(response)
    _owned_learner(db, parent, student_id)
    return _summary(db, student_id, filters)


@router.get("/parent/learners/{student_id}/assessments", response_model=AssessmentHistoryPage)
def parent_history(student_id: int, response: Response, cursor: str | None = None, limit: int = Query(20, ge=1, le=100), filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    _no_store(response)
    _owned_learner(db, parent, student_id)
    return _history(db, student_id, filters, cursor, limit)


@router.get("/parent/learners/{student_id}/subjects", response_model=PerformanceGroupResponse)
def parent_subjects(student_id: int, response: Response, filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    _no_store(response)
    _owned_learner(db, parent, student_id)
    return _groups(db, student_id, filters, "subject")


@router.get("/parent/learners/{student_id}/strands", response_model=PerformanceGroupResponse)
def parent_strands(student_id: int, response: Response, filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    _no_store(response)
    _owned_learner(db, parent, student_id)
    return _groups(db, student_id, filters, "strand")


@router.get("/parent/learners/{student_id}/trend", response_model=PerformanceTrendResponse)
def parent_trend(student_id: int, response: Response, dimension: Literal["subject", "strand"], key: str = Query(min_length=1, max_length=200), window_size: int = Query(10, ge=4, le=20), filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    _no_store(response)
    _owned_learner(db, parent, student_id)
    return _trend(db, student_id, filters, dimension, key, window_size)


@router.get("/parent/learners/{student_id}/activity", response_model=ActivityPage)
def parent_activity(student_id: int, response: Response, kind: Literal["assessment_released"] = "assessment_released", cursor: str | None = None, limit: int = Query(20, ge=1, le=100), filters: ProgressFilters = Depends(_common_filters), db: Session = Depends(get_db), parent: User = Depends(require_parent)):
    _no_store(response)
    _owned_learner(db, parent, student_id)
    return _activity(db, student_id, filters, cursor, limit)


@router.get("/student/{student_id}", response_model=ProgressSummary, deprecated=True)
def legacy_student_progress(student_id: int, response: Response, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    _no_store(response)
    student = ensure_student_access(db, current_user, student_id)
    items, _ = load_analytics(db, student_id, ProgressFilters())
    released = {item.attempt.id: item for item in items}
    attempts = db.scalars(
        select(AssessmentAttempt).where(AssessmentAttempt.student_id == student_id)
        .order_by(AssessmentAttempt.created_at.desc(), AssessmentAttempt.id.desc()).limit(10)
    ).all()
    return {
        "student": student, "attempts_count": len(items),
        "average_percentage": round(sum(item.percentage for item in items) / len(items), 2) if items else None,
        "recent_attempts": [{
            "assessment_id": attempt.id, "date": attempt.released_at or attempt.created_at,
            "grade": attempt.grade, "term": attempt.term, "subject": attempt.subject, "topic": attempt.topic,
            "has_answers": bool(attempt.student_answers_json), "is_marked": attempt.id in released,
            "status": "released" if attempt.id in released else attempt.status,
            "score": attempt.score if attempt.id in released else None,
            "total_marks": attempt.total_marks if attempt.id in released else None,
            "percentage": round(released[attempt.id].percentage, 2) if attempt.id in released else None,
        } for attempt in attempts], "learning_interactions": [],
    }


@router.get("/summary", deprecated=True)
def legacy_family_summary(parent: User = Depends(require_parent)):
    raise HTTPException(status_code=410, detail="Use the per-learner parent progress endpoints")
