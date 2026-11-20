import base64
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AssessmentAttempt, Assignment, AssignmentAuditEvent, Student, User

ACTIVE_OVERDUE_STATES = {"assigned", "started"}
LEARNER_VISIBLE_STATES = {"assigned", "started", "submitted", "completed", "cancelled"}
SUBMITTED_ASSESSMENT_STATES = {"submitted", "marking", "marking_failed", "needs_review", "marked"}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def parse_due_local(due_local: str, due_timezone: str, *, now: datetime | None = None) -> datetime:
    try:
        local = datetime.fromisoformat(due_local)
    except ValueError:
        raise HTTPException(status_code=400, detail="Due date must be a valid local ISO date and time") from None
    if local.tzinfo is not None:
        raise HTTPException(status_code=400, detail="due_local must not contain an offset; supply an IANA timezone")
    try:
        zone = ZoneInfo(due_timezone)
    except ZoneInfoNotFoundError:
        raise HTTPException(status_code=400, detail="Unknown due date timezone") from None
    fold_zero = local.replace(tzinfo=zone, fold=0)
    fold_one = local.replace(tzinfo=zone, fold=1)
    if fold_zero.utcoffset() != fold_one.utcoffset():
        raise HTTPException(status_code=400, detail="Ambiguous local due time is not supported")
    utc_value = fold_zero.astimezone(timezone.utc)
    if utc_value.astimezone(zone).replace(tzinfo=None) != local:
        raise HTTPException(status_code=400, detail="Local due time does not exist in that timezone")
    if utc_value <= as_utc(now or utc_now()):
        raise HTTPException(status_code=400, detail="Due date must be in the future")
    return utc_value


def owned_assignment(db: Session, parent: User, assignment_id: int) -> tuple[Assignment, Student]:
    row = db.execute(
        select(Assignment, Student)
        .join(Student, Student.id == Assignment.student_id)
        .where(
            Assignment.id == assignment_id,
            Assignment.parent_id == parent.id,
            Student.parent_id == parent.id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return row[0], row[1]


def assignment_audit(
    db: Session,
    assignment: Assignment,
    actor: User,
    event_type: str,
    previous_status: str | None,
    new_status: str,
    *,
    request_id: str | None = None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AssignmentAuditEvent(
            assignment_id=assignment.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            event_type=event_type,
            previous_status=previous_status,
            new_status=new_status,
            version=assignment.version,
            request_id=request_id,
            metadata_json=json.dumps(metadata, separators=(",", ":"), default=str) if metadata else None,
        )
    )


def allowed_actions(assignment: Assignment) -> list[str]:
    if assignment.status == "draft":
        return ["edit", "publish", "cancel"]
    if assignment.status == "assigned":
        return ["edit", "cancel"]
    if assignment.status == "started":
        return ["edit", "cancel"]
    if assignment.status == "submitted":
        return ["review_assessment"]
    if assignment.status == "completed":
        return ["view_assessment"]
    return []


def assignment_payload(assignment: Assignment, student: Student, *, detail: bool) -> dict:
    now = utc_now()
    due_at = as_utc(assignment.due_at)
    submitted_at = as_utc(assignment.submitted_at)
    assessment = assignment.assessment
    if assignment.status in {"assigned", "started", "submitted", "completed"} and assessment is None:
        raise HTTPException(status_code=503, detail="Assignment content is temporarily unavailable")
    payload = {
        "id": assignment.id,
        "student_id": assignment.student_id,
        "learner_name": student.name,
        "title": assignment.title,
        "grade": assignment.grade,
        "term": assignment.term,
        "subject": assignment.subject,
        "strand": assignment.strand,
        "difficulty": assignment.difficulty,
        "question_count": assignment.question_count,
        "status": assignment.status,
        "due_at": due_at,
        "is_overdue": bool(due_at and now > due_at and assignment.status in ACTIVE_OVERDUE_STATES),
        "is_late_submission": bool(due_at and submitted_at and submitted_at > due_at),
        "assessment_id": assignment.assessment_id,
        "assessment_status": assessment.status if assessment else None,
        "version": assignment.version,
        "published_at": as_utc(assignment.published_at),
        "started_at": as_utc(assignment.started_at),
        "submitted_at": submitted_at,
        "completed_at": as_utc(assignment.completed_at),
        "cancelled_at": as_utc(assignment.cancelled_at),
        "created_at": as_utc(assignment.created_at),
        "updated_at": as_utc(assignment.updated_at),
    }
    if detail:
        payload.update(
            {
                "instructions": assignment.instructions,
                "allowed_actions": allowed_actions(assignment),
                "linked_assessment": (
                    {
                        "assessment_id": assessment.id,
                        "status": assessment.status,
                        "review_path": f"/parent/assessments/{assessment.id}" if assessment.status != "ready" else None,
                    }
                    if assessment
                    else None
                ),
            }
        )
    return payload


def learner_assignment_is_visible(assignment: Assignment) -> bool:
    return assignment.status in LEARNER_VISIBLE_STATES and assignment.published_at is not None


def validate_assignment_assessment(assignment: Assignment) -> AssessmentAttempt:
    assessment = assignment.assessment
    if not assessment:
        raise HTTPException(status_code=503, detail="Assignment content is temporarily unavailable")
    if any(
        (
            assessment.student_id != assignment.student_id,
            assessment.grade != assignment.grade,
            assessment.term != assignment.term,
            assessment.subject != assignment.subject,
            assessment.topic != assignment.strand,
            assessment.difficulty != assignment.difficulty,
            assessment.question_count != assignment.question_count,
        )
    ):
        raise HTTPException(status_code=503, detail="Assignment content is temporarily unavailable")
    if assignment.status in {"assigned", "started", "cancelled"} and assessment.status != "ready":
        raise HTTPException(status_code=503, detail="Assignment content is temporarily unavailable")
    if assignment.status == "submitted" and assessment.status not in SUBMITTED_ASSESSMENT_STATES:
        raise HTTPException(status_code=503, detail="Assignment content is temporarily unavailable")
    if assignment.status == "completed" and (
        assessment.status != "released" or not assessment.released_at or not assessment.result_json
    ):
        raise HTTPException(status_code=503, detail="Assignment content is temporarily unavailable")
    return assessment


def learner_assignment_payload(assignment: Assignment, *, detail: bool) -> dict:
    if not learner_assignment_is_visible(assignment):
        raise HTTPException(status_code=404, detail="Assignment not found")
    assessment = validate_assignment_assessment(assignment)
    now = utc_now()
    due_at = as_utc(assignment.due_at)
    submitted_at = as_utc(assignment.submitted_at)
    feedback_available = assignment.status == "completed" and assessment.status == "released"
    next_action = {
        "assigned": "start",
        "started": "continue",
        "submitted": "view_submission",
        "completed": "view_feedback",
    }.get(assignment.status)
    payload = {
        "id": assignment.id,
        "title": assignment.title,
        "grade": assignment.grade,
        "term": assignment.term,
        "subject": assignment.subject,
        "strand": assignment.strand,
        "difficulty": assignment.difficulty,
        "question_count": assignment.question_count,
        "status": assignment.status,
        "due_at": due_at,
        "is_overdue": bool(due_at and now > due_at and assignment.status in ACTIVE_OVERDUE_STATES),
        "is_late_submission": bool(due_at and submitted_at and submitted_at > due_at),
        "has_started": bool(assignment.started_at or assignment.status in {"started", "submitted", "completed"}),
        "has_submitted": assignment.status in {"submitted", "completed"},
        "feedback_available": feedback_available,
        "assessment_id": None if assignment.status == "cancelled" else assessment.id,
        "assessment_status": assessment.status,
        "next_action": next_action,
        "published_at": as_utc(assignment.published_at),
        "started_at": as_utc(assignment.started_at),
        "submitted_at": submitted_at,
        "completed_at": as_utc(assignment.completed_at),
        "updated_at": as_utc(assignment.updated_at),
    }
    if detail:
        payload.update(
            {
                "instructions": assignment.instructions,
                "allowed_actions": [next_action] if next_action else [],
            }
        )
    return payload


def encode_cursor(updated_at: datetime, assignment_id: int) -> str:
    raw = json.dumps([as_utc(updated_at).isoformat(), assignment_id], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.urlsafe_b64decode(padded).decode())
        timestamp = datetime.fromisoformat(value[0])
        assignment_id = int(value[1])
        if timestamp.tzinfo is None:
            raise ValueError
        return timestamp.astimezone(timezone.utc), assignment_id
    except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=422, detail="Invalid assignment cursor") from None
