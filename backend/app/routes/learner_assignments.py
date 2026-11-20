from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import AssessmentAttempt, Assignment, User
from ..schemas import (
    LearnerAssignmentDetail,
    LearnerAssignmentPage,
    LearnerAssignmentStartRequest,
    LearnerAssignmentStartResponse,
)
from ..security import require_learner
from ..services.assignments import (
    LEARNER_VISIBLE_STATES,
    SUBMITTED_ASSESSMENT_STATES,
    as_utc,
    assignment_audit,
    decode_cursor,
    encode_cursor,
    learner_assignment_payload,
    utc_now,
    validate_assignment_assessment,
)

router = APIRouter(prefix="/learner/assignments", tags=["learner assignments"])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _learner_assignment(db: Session, learner: User, assignment_id: int) -> Assignment:
    assignment = db.scalar(
        select(Assignment).options(joinedload(Assignment.assessment)).where(
            Assignment.id == assignment_id,
            Assignment.student_id == learner.student_id,
            Assignment.status.in_(LEARNER_VISIBLE_STATES),
            Assignment.published_at.is_not(None),
        )
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return assignment


def _valid_linkage():
    return and_(
        Assignment.assessment_id == AssessmentAttempt.id,
        AssessmentAttempt.student_id == Assignment.student_id,
        AssessmentAttempt.grade == Assignment.grade,
        AssessmentAttempt.term == Assignment.term,
        AssessmentAttempt.subject == Assignment.subject,
        AssessmentAttempt.topic == Assignment.strand,
        AssessmentAttempt.difficulty == Assignment.difficulty,
        AssessmentAttempt.question_count == Assignment.question_count,
        or_(
            and_(
                Assignment.status.in_(["assigned", "started", "cancelled"]),
                AssessmentAttempt.status == "ready",
            ),
            and_(
                Assignment.status == "submitted",
                AssessmentAttempt.status.in_(SUBMITTED_ASSESSMENT_STATES),
            ),
            and_(
                Assignment.status == "completed",
                AssessmentAttempt.status == "released",
                AssessmentAttempt.released_at.is_not(None),
                AssessmentAttempt.result_json.is_not(None),
            ),
        ),
    )


def _start_response(assignment: Assignment) -> dict:
    assessment = validate_assignment_assessment(assignment)
    return {
        "assignment": learner_assignment_payload(assignment, detail=True),
        "assessment_id": assessment.id,
        "practice_path": f"/learner/practice/{assessment.id}",
    }


@router.get(
    "",
    response_model=LearnerAssignmentPage,
    summary="List the authenticated learner's published assignments",
    responses={401: {"description": "Invalid or expired learner session"}, 422: {"description": "Invalid filter or cursor"}},
)
def list_learner_assignments(
    response: Response,
    assignment_status: str | None = Query(default=None, alias="status"),
    subject: str | None = Query(default=None, max_length=120),
    due: str | None = Query(default=None, pattern="^(overdue|upcoming|none)$"),
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    """Return a bounded, newest-published-first page scoped only from the learner token."""
    _no_store(response)
    if assignment_status and assignment_status not in LEARNER_VISIBLE_STATES:
        raise HTTPException(status_code=422, detail="Unsupported assignment status filter")
    normalized_subject = subject.strip() if subject is not None else None
    if subject is not None and not normalized_subject:
        raise HTTPException(status_code=422, detail="Subject filter cannot be empty")

    now = utc_now()
    query = (
        select(Assignment)
        .options(joinedload(Assignment.assessment))
        .join(AssessmentAttempt, AssessmentAttempt.id == Assignment.assessment_id)
        .where(
            Assignment.student_id == learner.student_id,
            Assignment.status.in_(LEARNER_VISIBLE_STATES),
            Assignment.published_at.is_not(None),
            _valid_linkage(),
        )
    )
    if assignment_status:
        query = query.where(Assignment.status == assignment_status)
    if normalized_subject:
        query = query.where(func.lower(Assignment.subject) == normalized_subject.lower())
    if due == "overdue":
        query = query.where(
            Assignment.due_at.is_not(None),
            Assignment.due_at < now,
            Assignment.status.in_(["assigned", "started"]),
        )
    elif due == "upcoming":
        query = query.where(
            Assignment.due_at.is_not(None),
            Assignment.due_at >= now,
            Assignment.status.in_(["assigned", "started"]),
        )
    elif due == "none":
        query = query.where(Assignment.due_at.is_(None))
    if cursor:
        published_at, assignment_id = decode_cursor(cursor)
        query = query.where(
            or_(
                Assignment.published_at < published_at,
                and_(Assignment.published_at == published_at, Assignment.id < assignment_id),
            )
        )

    rows = db.scalars(
        query.order_by(Assignment.published_at.desc(), Assignment.id.desc()).limit(limit + 1)
    ).all()
    visible = rows[:limit]
    return {
        "items": [learner_assignment_payload(assignment, detail=False) for assignment in visible],
        "next_cursor": (
            encode_cursor(visible[-1].published_at, visible[-1].id)
            if len(rows) > limit and visible
            else None
        ),
    }


@router.get(
    "/{assignment_id}",
    response_model=LearnerAssignmentDetail,
    summary="Read one learner-owned published assignment",
    responses={
        401: {"description": "Invalid or expired learner session"},
        404: {"description": "Assignment absent, unpublished, or outside learner scope"},
        503: {"description": "Persisted assignment/assessment invariant is unavailable"},
    },
)
def get_learner_assignment(
    assignment_id: int,
    response: Response,
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    """Return learner-safe detail without parent, audit, marking, or answer-key data."""
    _no_store(response)
    return learner_assignment_payload(_learner_assignment(db, learner, assignment_id), detail=True)


@router.post(
    "/{assignment_id}/start",
    response_model=LearnerAssignmentStartResponse,
    summary="Start or safely resume a learner assignment",
    responses={
        401: {"description": "Invalid or expired learner session"},
        404: {"description": "Assignment absent, unpublished, or outside learner scope"},
        409: {"description": "Assignment state does not allow start or request ID conflicts"},
        503: {"description": "Linked assessment is missing or inconsistent"},
    },
)
def start_learner_assignment(
    assignment_id: int,
    payload: LearnerAssignmentStartRequest,
    response: Response,
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    """Atomically transition assigned to started; retries reuse the same ready assessment."""
    _no_store(response)
    assignment = _learner_assignment(db, learner, assignment_id)
    validate_assignment_assessment(assignment)
    if assignment.status == "started":
        return _start_response(assignment)
    if assignment.status != "assigned":
        raise HTTPException(status_code=409, detail="Assignment cannot be started in its current state")
    if assignment.start_request_id:
        raise HTTPException(status_code=503, detail="Assignment start state is temporarily unavailable")
    other = db.scalar(
        select(Assignment.id).where(
            Assignment.start_request_id == payload.request_id,
            Assignment.id != assignment.id,
        )
    )
    if other:
        raise HTTPException(status_code=409, detail="Assignment start request ID was already used")

    previous_version = assignment.version
    now = utc_now()
    changed = db.execute(
        update(Assignment)
        .where(
            Assignment.id == assignment.id,
            Assignment.student_id == learner.student_id,
            Assignment.status == "assigned",
            Assignment.version == previous_version,
            Assignment.start_request_id.is_(None),
        )
        .values(
            status="started",
            start_request_id=payload.request_id,
            started_at=now,
            updated_at=now,
            version=Assignment.version + 1,
        )
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        db.rollback()
        current = _learner_assignment(db, learner, assignment_id)
        if current.status == "started":
            return _start_response(current)
        raise HTTPException(status_code=409, detail="Assignment changed before it could be started")

    db.expire_all()
    assignment = db.get(Assignment, assignment_id)
    assert assignment is not None
    assignment_audit(
        db,
        assignment,
        learner,
        "assignment_started",
        "assigned",
        "started",
        request_id=payload.request_id,
        metadata={"late_start": bool(assignment.due_at and now > as_utc(assignment.due_at))},
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        current = _learner_assignment(db, learner, assignment_id)
        if current.status == "started":
            return _start_response(current)
        raise HTTPException(status_code=409, detail="Assignment start request ID was already used") from None
    db.refresh(assignment)
    return _start_response(assignment)
