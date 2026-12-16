import base64
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AssessmentAttempt, Student, User
from ..schemas import ParentDashboardResponse
from ..security import require_parent
from ..services.progress_analytics import ProgressFilters, build_summary, history_item, load_analytics, utc_datetime
from .assessment_workflow import PARENT_VISIBLE_STATES

router = APIRouter(prefix="/parent/dashboard", tags=["parent dashboard"])
REVIEW_STATES = ("submitted", "marking", "marking_failed", "needs_review", "marked")


def _encode_cursor(attempt: AssessmentAttempt) -> str:
    submitted_at = utc_datetime(attempt.submitted_at or attempt.created_at)
    payload = json.dumps([submitted_at.isoformat(), attempt.id], separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).rstrip(b"=").decode()


def _decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value, assessment_id = json.loads(base64.urlsafe_b64decode(padded).decode())
        submitted_at = datetime.fromisoformat(value)
        if submitted_at.utcoffset() is None or not isinstance(assessment_id, int):
            raise ValueError
        return submitted_at.astimezone(timezone.utc), assessment_id
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid review cursor") from None


def _assessment_item(attempt: AssessmentAttempt, learner: Student) -> dict:
    return {
        "assessment_id": attempt.id, "student_id": learner.id, "learner_name": learner.name,
        "grade": attempt.grade, "term": attempt.term, "subject": attempt.subject, "strand": attempt.topic,
        "status": attempt.status, "submitted_at": attempt.submitted_at,
        "marking_completed_at": attempt.marking_completed_at, "released_at": attempt.released_at,
    }


@router.get("", response_model=ParentDashboardResponse)
def parent_dashboard(
    response: Response,
    student_id: int | None = Query(default=None, ge=1),
    review_cursor: str | None = None,
    review_limit: int = Query(default=5, ge=1, le=20),
    recent_limit: int = Query(default=5, ge=1, le=10),
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    response.headers["Cache-Control"] = "no-store"
    learners = db.scalars(
        select(Student).where(Student.parent_id == parent.id)
        .order_by(Student.created_at.desc(), Student.id.desc()).limit(100)
    ).all()
    selected = next((learner for learner in learners if learner.id == student_id), None) if student_id else (learners[0] if learners else None)
    if student_id is not None and selected is None:
        raise HTTPException(status_code=404, detail="Learner not found")

    empty_counts = {status: 0 for status in REVIEW_STATES}
    if selected is None:
        return {
            "parent": {"id": parent.id, "full_name": parent.full_name, "email": parent.email},
            "learners": learners, "selected_learner": None, "progress": None, "recent_released": [],
            "review_counts": empty_counts, "review_queue": {"items": [], "next_cursor": None},
        }

    filters = ProgressFilters()
    eligible, _ = load_analytics(db, selected.id, filters)
    count_rows = db.execute(
        select(AssessmentAttempt.status, func.count(AssessmentAttempt.id))
        .where(AssessmentAttempt.student_id == selected.id, AssessmentAttempt.status.in_(PARENT_VISIBLE_STATES))
        .group_by(AssessmentAttempt.status)
    ).all()
    counts = {**empty_counts, **{status: count for status, count in count_rows if status in empty_counts}}

    queue_query = (
        select(AssessmentAttempt, Student).join(Student, Student.id == AssessmentAttempt.student_id)
        .where(Student.id == selected.id, Student.parent_id == parent.id, AssessmentAttempt.status.in_(REVIEW_STATES))
    )
    if review_cursor:
        cursor_time, cursor_id = _decode_cursor(review_cursor)
        queue_query = queue_query.where(or_(
            AssessmentAttempt.submitted_at < cursor_time,
            and_(AssessmentAttempt.submitted_at == cursor_time, AssessmentAttempt.id < cursor_id),
        ))
    rows = db.execute(
        queue_query.order_by(AssessmentAttempt.submitted_at.desc(), AssessmentAttempt.id.desc()).limit(review_limit + 1)
    ).all()
    visible = rows[:review_limit]
    next_cursor = _encode_cursor(visible[-1][0]) if len(rows) > review_limit and visible else None
    return {
        "parent": {"id": parent.id, "full_name": parent.full_name, "email": parent.email},
        "learners": learners, "selected_learner": selected,
        "progress": build_summary(db, selected.id, filters),
        "recent_released": [history_item(item) for item in eligible[:recent_limit]],
        "review_counts": counts,
        "review_queue": {"items": [_assessment_item(attempt, learner) for attempt, learner in visible], "next_cursor": next_cursor},
    }
