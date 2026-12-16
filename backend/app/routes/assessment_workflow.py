import json
import logging
from datetime import datetime, timedelta, timezone
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, Query
from openai import APIConnectionError, APIStatusError, APITimeoutError, RateLimitError
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..access import ensure_assessment_access
from ..config import get_settings
from ..database import get_db
from ..models import AssessmentAttempt, AssessmentAuditEvent, Assignment, Student, User
from ..schemas import (
    AssessmentActionRequest,
    AssessmentStatusResponse,
    LearnerAssessmentListItem,
    LearnerAssessmentSubmissionReceipt,
    LearnerAssessmentSubmissionRequest,
    LearnerReleasedFeedback,
    ParentAssessmentDetail,
    ParentAssessmentListItem,
    ParentAssessmentPage,
    RevisionSubmitResponse,
)
from ..security import require_learner, require_parent
from ..services.security_controls import ACADEMIC_PURPOSES, AI_PURPOSE, require_student_consent
from ..services.assignments import (
    as_utc,
    assignment_audit,
    decode_cursor,
    encode_cursor,
)
from ..services.openai_service import mark_revision_answers
from ..services.admin_controls import require_operation_enabled
from ..services.ai_governance import fail_ai_operation, finalize_ai_operation, reserve_ai_operation

router = APIRouter(prefix="/revision", tags=["assessment workflow"])
settings = get_settings()
logger = logging.getLogger(__name__)

SUBMITTED_STATES = {"submitted", "marking", "marking_failed", "needs_review", "marked", "released"}
PARENT_VISIBLE_STATES = {"submitted", "marking", "marking_failed", "needs_review", "marked", "released"}


def _marking_provider() -> tuple[str, str]:
    if settings.mock_ai_mode or not settings.openai_api_key or settings.openai_api_key.startswith("replace"):
        return "mock", "deterministic-mock"
    return "openai", settings.openai_model


def _marking_failure(error: Exception) -> tuple[str, int, str, bool]:
    """Return a safe category, HTTP status, message and retryability flag."""
    if isinstance(error, RateLimitError) or getattr(error, "status_code", None) == 429:
        return "provider_rate_limit", 429, "AI marking is busy. Your submission is saved. Please try again shortly.", True
    if isinstance(error, (APITimeoutError, TimeoutError)):
        return "provider_timeout", 503, "AI marking timed out. Your submission is saved. Please retry.", True
    if isinstance(error, APIConnectionError):
        return "provider_connection", 503, "AI marking is temporarily unavailable. Your submission is saved. Please retry.", True
    if isinstance(error, APIStatusError):
        status_code = getattr(error, "status_code", 0)
        if status_code in {408, 409, 500, 502, 503, 504}:
            return "provider_transient", 503, "AI marking is temporarily unavailable. Your submission is saved. Please retry.", True
        return "provider_rejected", 502, "AI marking could not process this assessment safely. Your submission is saved.", False
    if isinstance(error, (ValueError, TypeError, json.JSONDecodeError)):
        return "invalid_provider_output", 502, "AI marking returned an invalid result. Your submission is saved.", False
    return "unexpected_marking_error", 503, "AI marking is temporarily unavailable. Your submission is saved. Please retry.", True


def _record_marking_failure(
    db: Session,
    *,
    assessment_id: int,
    request_id: str,
    parent: User,
    category: str,
    retryable: bool,
) -> None:
    """Recover the locally reserved assessment without retaining provider content."""
    db.rollback()
    attempt = db.get(AssessmentAttempt, assessment_id)
    if not attempt or attempt.status != "marking" or attempt.marking_request_id != request_id:
        return
    attempt.status = "marking_failed"
    attempt.marking_error = "Marking could not be completed safely"
    _audit(
        db,
        attempt,
        parent,
        "marking_failed",
        "marking",
        "marking_failed",
        attempt.marking_version + 1,
        {"category": category, "retryable": retryable},
    )
    db.commit()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _audit(
    db: Session,
    attempt: AssessmentAttempt,
    actor: User,
    event_type: str,
    previous_status: str | None,
    new_status: str,
    version: int | None = None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AssessmentAuditEvent(
            assessment_id=attempt.id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            event_type=event_type,
            previous_status=previous_status,
            new_status=new_status,
            version=version,
            metadata_json=json.dumps(metadata, separators=(",", ":")) if metadata else None,
        )
    )


def record_assessment_created(db: Session, attempt: AssessmentAttempt, actor: User, previous_status: str = "created") -> None:
    _audit(db, attempt, actor, "assessment_created", previous_status, "ready")


def _questions(attempt: AssessmentAttempt) -> list[dict]:
    try:
        questions = json.loads(attempt.questions_json)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="Assessment content is unavailable") from None
    if not isinstance(questions, list) or not questions:
        raise HTTPException(status_code=503, detail="Assessment content is unavailable")
    return questions


def _normalize_answers(attempt: AssessmentAttempt, answers) -> list[dict]:
    question_ids = [item.get("id") for item in _questions(attempt)]
    if any(not isinstance(item, int) for item in question_ids) or len(set(question_ids)) != len(question_ids):
        raise HTTPException(status_code=503, detail="Assessment content is unavailable")
    submitted_ids = [item.question_id for item in answers]
    if len(set(submitted_ids)) != len(submitted_ids):
        raise HTTPException(status_code=422, detail="Each question may be answered only once")
    if any(question_id not in question_ids for question_id in submitted_ids):
        raise HTTPException(status_code=422, detail="An answer references an unknown question")
    answer_map = {item.question_id: item.answer.strip() for item in answers}
    return [{"question_id": question_id, "answer": answer_map.get(question_id, "")} for question_id in question_ids]


def _answers_equal(left: list[dict], right: list[dict]) -> bool:
    """Compare canonical answer content while preserving historical submissions."""
    canonical = lambda items: [
        {"question_id": item.get("question_id"), "answer": str(item.get("answer", "")).strip()}
        for item in items
    ]
    return canonical(left) == canonical(right)


def _stored_answers(attempt: AssessmentAttempt) -> list[dict]:
    if not attempt.student_answers_json:
        return []
    try:
        value = json.loads(attempt.student_answers_json)
    except json.JSONDecodeError:
        raise HTTPException(status_code=503, detail="Submitted answers are unavailable") from None
    if not isinstance(value, list):
        raise HTTPException(status_code=503, detail="Submitted answers are unavailable")
    return value


def _receipt(attempt: AssessmentAttempt) -> dict:
    answers = _stored_answers(attempt)
    answered = sum(1 for item in answers if str(item.get("answer", "")).strip())
    if not attempt.submitted_at:
        raise HTTPException(status_code=503, detail="Submission receipt is unavailable")
    return {
        "assessment_id": attempt.id,
        "status": attempt.status,
        "submission_version": attempt.submission_version,
        "submitted_at": attempt.submitted_at,
        "answered_count": answered,
        "unanswered_count": len(answers) - answered,
        "message": "Answers submitted and locked. A parent can now review and mark this assessment.",
    }


def _owned_parent_attempt(db: Session, parent: User, assessment_id: int) -> tuple[AssessmentAttempt, Student]:
    row = db.execute(
        select(AssessmentAttempt, Student)
        .join(Student, Student.id == AssessmentAttempt.student_id)
        .where(AssessmentAttempt.id == assessment_id, Student.parent_id == parent.id)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return row[0], row[1]


def _result_payload(attempt: AssessmentAttempt) -> dict | None:
    if not attempt.result_json:
        return None
    try:
        result = json.loads(attempt.result_json)
    except json.JSONDecodeError:
        raise HTTPException(status_code=503, detail="Marking result is unavailable") from None
    return {"assessment_id": attempt.id, **result}


def _validate_result(attempt: AssessmentAttempt, raw: dict) -> dict:
    questions = _questions(attempt)
    answers = _stored_answers(attempt)
    try:
        validated = RevisionSubmitResponse.model_validate({"assessment_id": attempt.id, **raw})
    except Exception:
        raise ValueError("invalid marking structure") from None
    expected_ids = {item["id"] for item in questions}
    marked_ids = [item.question_id for item in validated.marked_questions]
    if set(marked_ids) != expected_ids or len(marked_ids) != len(expected_ids):
        raise ValueError("invalid marked question ids")
    answer_map = {item["question_id"]: item["answer"] for item in answers}
    question_map = {item["id"]: item for item in questions}
    for item in validated.marked_questions:
        source = question_map[item.question_id]
        if item.student_answer != answer_map[item.question_id]:
            raise ValueError("marked answer differs from submitted snapshot")
        if item.question != source.get("question") or item.expected_answer != source.get("expected_answer"):
            raise ValueError("marked question content differs from assessment snapshot")
        if abs(float(item.total_marks) - float(source.get("marks", 0))) > 0.001:
            raise ValueError("marked total differs from assessment snapshot")
        if item.marks_awarded < 0 or item.marks_awarded > item.total_marks:
            raise ValueError("invalid marks")
    if validated.score < 0 or validated.total_marks <= 0 or validated.score > validated.total_marks:
        raise ValueError("invalid score")
    awarded = sum(float(item.marks_awarded) for item in validated.marked_questions)
    available = sum(float(item.total_marks) for item in validated.marked_questions)
    percentage = round((awarded / available) * 100, 2)
    if abs(float(validated.score) - awarded) > 0.001 or abs(float(validated.total_marks) - available) > 0.001:
        raise ValueError("marking totals are inconsistent")
    if abs(float(validated.percentage) - percentage) > 0.01:
        raise ValueError("marking percentage is inconsistent")
    return validated.model_dump(exclude={"assessment_id"})


@router.post("/learner/{assessment_id}/submit", response_model=LearnerAssessmentSubmissionReceipt)
def submit_learner_assessment(
    assessment_id: int,
    payload: LearnerAssessmentSubmissionRequest,
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    attempt = ensure_assessment_access(db, learner, assessment_id)
    normalized = _normalize_answers(attempt, payload.answers)
    if attempt.status in SUBMITTED_STATES:
        if _answers_equal(normalized, _stored_answers(attempt)):
            return _receipt(attempt)
        raise HTTPException(status_code=409, detail="Submitted answers are locked and cannot be changed")
    if attempt.status != "ready":
        raise HTTPException(status_code=409, detail=f"Assessment cannot be submitted from status '{attempt.status}'")

    assignment = db.scalar(select(Assignment).where(Assignment.assessment_id == attempt.id))
    if assignment and assignment.status not in {"assigned", "started"}:
        if assignment.status == "cancelled":
            raise HTTPException(status_code=409, detail="This assignment was cancelled")
        raise HTTPException(status_code=409, detail="Assignment cannot be submitted in its current state")

    unanswered_question_ids = [item["question_id"] for item in normalized if not item["answer"]]
    if unanswered_question_ids:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "All required questions must be answered before submission",
                "unanswered_count": len(unanswered_question_ids),
                "unanswered_question_ids": unanswered_question_ids,
            },
        )

    now = _utc_now()
    try:
        changed = db.execute(
            update(AssessmentAttempt)
            .where(AssessmentAttempt.id == attempt.id, AssessmentAttempt.status == "ready")
            .values(
                status="submitted",
                student_answers_json=json.dumps(normalized, ensure_ascii=False),
                submission_request_id=payload.request_id,
                submission_version=AssessmentAttempt.submission_version + 1,
                submitted_at=now,
            )
            .execution_options(synchronize_session=False)
        )
        if changed.rowcount != 1:
            db.rollback()
            refreshed = db.get(AssessmentAttempt, attempt.id)
            if refreshed and _answers_equal(normalized, _stored_answers(refreshed)):
                return _receipt(refreshed)
            raise HTTPException(status_code=409, detail="Assessment was already submitted")
        if assignment:
            assignment_change = db.execute(
                update(Assignment)
                .where(
                    Assignment.id == assignment.id,
                    Assignment.version == assignment.version,
                    Assignment.status.in_(["assigned", "started"]),
                )
                .values(
                    status="submitted",
                    started_at=assignment.started_at or now,
                    submitted_at=now,
                    updated_at=now,
                    version=Assignment.version + 1,
                )
                .execution_options(synchronize_session=False)
            )
            if assignment_change.rowcount != 1:
                db.rollback()
                raise HTTPException(status_code=409, detail="Assignment changed before submission completed")
        db.expire_all()
        attempt = db.get(AssessmentAttempt, assessment_id)
        assert attempt is not None
        _audit(db, attempt, learner, "answers_submitted", "ready", "submitted", attempt.submission_version, {"unanswered_count": 0})
        if assignment:
            assignment = db.get(Assignment, assignment.id)
            assert assignment is not None
            due_at = as_utc(assignment.due_at)
            assignment_audit(
                db,
                assignment,
                learner,
                "assignment_submitted",
                "started" if assignment.started_at and assignment.started_at != assignment.submitted_at else "assigned",
                "submitted",
                request_id=payload.request_id,
                metadata={"late_submission": bool(due_at and now > due_at)},
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.submission_request_id == payload.request_id))
        if duplicate and duplicate.id == attempt.id and _answers_equal(normalized, _stored_answers(duplicate)):
            return _receipt(duplicate)
        raise HTTPException(status_code=409, detail="Submission request ID was already used") from None
    db.refresh(attempt)
    return _receipt(attempt)


@router.get("/learner/{assessment_id}/submission", response_model=LearnerAssessmentSubmissionReceipt)
def learner_submission_status(
    assessment_id: int,
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    attempt = ensure_assessment_access(db, learner, assessment_id)
    if attempt.status not in SUBMITTED_STATES:
        raise HTTPException(status_code=409, detail="Assessment has not been submitted")
    return _receipt(attempt)


@router.get("/learner/{assessment_id}/feedback", response_model=LearnerReleasedFeedback)
def learner_released_feedback(
    assessment_id: int,
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    attempt = ensure_assessment_access(db, learner, assessment_id)
    if attempt.status != "released" or not attempt.released_at:
        raise HTTPException(status_code=403, detail="Results have not been released")
    result = _result_payload(attempt)
    if not result:
        raise HTTPException(status_code=503, detail="Released result is unavailable")
    return {"assessment_id": attempt.id, "subject": attempt.subject, "strand": attempt.topic, "released_at": attempt.released_at, "result": result}


@router.get("/learner/assessments", response_model=list[LearnerAssessmentListItem])
def learner_assessments(
    db: Session = Depends(get_db),
    learner: User = Depends(require_learner),
):
    attempts = db.scalars(
        select(AssessmentAttempt)
        .where(AssessmentAttempt.student_id == learner.student_id, AssessmentAttempt.status != "created")
        .order_by(AssessmentAttempt.created_at.desc(), AssessmentAttempt.id.desc())
        .limit(20)
    ).all()
    return [
        {
            "assessment_id": attempt.id,
            "subject": attempt.subject,
            "strand": attempt.topic,
            "status": attempt.status,
            "submitted_at": attempt.submitted_at,
            "released_at": attempt.released_at,
        }
        for attempt in attempts
    ]


@router.get("/parent/assessments", response_model=list[ParentAssessmentListItem])
def parent_assessments_legacy(
    student_id: int | None = Query(default=None),
    assessment_status: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    if assessment_status and assessment_status not in PARENT_VISIBLE_STATES:
        raise HTTPException(status_code=422, detail="Unsupported assessment status filter")
    query = (
        select(AssessmentAttempt, Student)
        .join(Student, Student.id == AssessmentAttempt.student_id)
        .where(Student.parent_id == parent.id, AssessmentAttempt.status.in_(PARENT_VISIBLE_STATES))
        .order_by(AssessmentAttempt.submitted_at.desc(), AssessmentAttempt.id.desc())
    )
    if student_id is not None:
        owned = db.scalar(select(Student.id).where(Student.id == student_id, Student.parent_id == parent.id))
        if not owned:
            raise HTTPException(status_code=404, detail="Learner not found")
        query = query.where(AssessmentAttempt.student_id == student_id)
    if assessment_status:
        query = query.where(AssessmentAttempt.status == assessment_status)
    return [
        {
            "assessment_id": attempt.id, "student_id": student.id, "learner_name": student.name,
            "grade": attempt.grade, "term": attempt.term, "subject": attempt.subject, "strand": attempt.topic,
            "status": attempt.status, "submitted_at": attempt.submitted_at,
            "marking_completed_at": attempt.marking_completed_at, "released_at": attempt.released_at,
        }
        for attempt, student in db.execute(query).all()
    ]


@router.get("/parent/assessments/page", response_model=ParentAssessmentPage)
def parent_assessments(
    student_id: int | None = Query(default=None),
    assessment_status: str | None = Query(default=None, alias="status"),
    cursor: str | None = Query(default=None, min_length=1, max_length=512),
    limit: int = Query(default=8, ge=1, le=25),
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    if assessment_status and assessment_status not in PARENT_VISIBLE_STATES:
        raise HTTPException(status_code=422, detail="Unsupported assessment status filter")
    query = (
        select(AssessmentAttempt, Student)
        .join(Student, Student.id == AssessmentAttempt.student_id)
        .where(Student.parent_id == parent.id, AssessmentAttempt.status.in_(PARENT_VISIBLE_STATES))
        .order_by(AssessmentAttempt.submitted_at.desc(), AssessmentAttempt.id.desc())
    )
    if student_id is not None:
        owned = db.scalar(select(Student.id).where(Student.id == student_id, Student.parent_id == parent.id))
        if not owned:
            raise HTTPException(status_code=404, detail="Learner not found")
        query = query.where(AssessmentAttempt.student_id == student_id)
    if assessment_status:
        query = query.where(AssessmentAttempt.status == assessment_status)
    if cursor:
        cursor_time, cursor_id = decode_cursor(cursor)
        query = query.where(
            or_(
                AssessmentAttempt.submitted_at < cursor_time,
                and_(AssessmentAttempt.submitted_at == cursor_time, AssessmentAttempt.id < cursor_id),
            )
        )
    rows = db.execute(query.limit(limit + 1)).all()
    visible = rows[:limit]
    items = [
        {
            "assessment_id": attempt.id, "student_id": student.id, "learner_name": student.name,
            "grade": attempt.grade, "term": attempt.term, "subject": attempt.subject, "strand": attempt.topic,
            "status": attempt.status, "submitted_at": attempt.submitted_at,
            "marking_completed_at": attempt.marking_completed_at, "released_at": attempt.released_at,
        }
        for attempt, student in visible
    ]
    next_cursor = None
    if len(rows) > limit and visible:
        last_attempt = visible[-1][0]
        if last_attempt.submitted_at:
            next_cursor = encode_cursor(last_attempt.submitted_at, last_attempt.id)
    return {"items": items, "next_cursor": next_cursor}


@router.get("/parent/assessments/{assessment_id}", response_model=ParentAssessmentDetail)
def parent_assessment_detail(
    assessment_id: int,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    attempt, student = _owned_parent_attempt(db, parent, assessment_id)
    if attempt.status not in PARENT_VISIBLE_STATES:
        raise HTTPException(status_code=409, detail="Assessment has not been submitted")
    events = db.scalars(select(AssessmentAuditEvent).where(AssessmentAuditEvent.assessment_id == attempt.id).order_by(AssessmentAuditEvent.id)).all()
    return {
        "assessment_id": attempt.id, "student_id": student.id, "learner_name": student.name,
        "grade": attempt.grade, "term": attempt.term, "subject": attempt.subject, "strand": attempt.topic,
        "difficulty": attempt.difficulty, "status": attempt.status, "questions": _questions(attempt),
        "answers": _stored_answers(attempt), "result": _result_payload(attempt), "submitted_at": attempt.submitted_at,
        "marking_completed_at": attempt.marking_completed_at, "reviewed_at": attempt.reviewed_at,
        "released_at": attempt.released_at, "audit_events": events,
    }


@router.post("/parent/assessments/{assessment_id}/mark", response_model=ParentAssessmentDetail)
def mark_parent_assessment(
    assessment_id: int,
    payload: AssessmentActionRequest,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    attempt, _ = _owned_parent_attempt(db, parent, assessment_id)
    required_purposes = set(ACADEMIC_PURPOSES)
    if settings.live_ai_processing_enabled:
        required_purposes.add(AI_PURPOSE)
    require_student_consent(db, attempt.student_id, required_purposes)
    controls = require_operation_enabled(db, "ai_marking")
    if attempt.status in {"needs_review", "marked", "released"} and attempt.result_json:
        return parent_assessment_detail(assessment_id, db, parent)
    if attempt.status == "marking":
        raise HTTPException(status_code=409, detail="Marking is already in progress")
    if attempt.status not in {"submitted", "marking_failed"}:
        raise HTTPException(status_code=409, detail=f"Assessment cannot be marked from status '{attempt.status}'")
    if attempt.status == "marking_failed" and attempt.marking_request_id == payload.request_id:
        raise HTTPException(status_code=409, detail="Use a new request ID to retry failed marking")

    cutoff = _utc_now() - timedelta(hours=1)
    marking_count = db.scalar(select(func.count(AssessmentAuditEvent.id)).where(
        AssessmentAuditEvent.actor_user_id == parent.id,
        AssessmentAuditEvent.event_type == "marking_requested",
        AssessmentAuditEvent.created_at >= cutoff,
    )) or 0
    if marking_count >= controls.max_marking_requests_per_hour:
        raise HTTPException(status_code=429, detail="Marking request limit reached. Please try again later.")

    previous_status = attempt.status
    provider, model = _marking_provider()
    started_at = perf_counter()
    ai_reservation = reserve_ai_operation(
        operation_type="assessment_marking", request_reference=payload.request_id,
        parent_id=parent.id, student_id=attempt.student_id,
    )
    try:
        reserved = db.execute(
            update(AssessmentAttempt)
            .where(AssessmentAttempt.id == attempt.id, AssessmentAttempt.status == previous_status)
            .values(
                status="marking",
                marking_request_id=payload.request_id,
                marking_requested_at=_utc_now(),
                marking_error=None,
            )
            .execution_options(synchronize_session=False)
        )
        if reserved.rowcount != 1:
            fail_ai_operation(ai_reservation.id, provider_called=False)
            db.rollback()
            current = db.get(AssessmentAttempt, attempt.id)
            if current and current.status in {"needs_review", "marked", "released"} and current.result_json:
                return parent_assessment_detail(assessment_id, db, parent)
            raise HTTPException(status_code=409, detail="Marking is already in progress")
        db.expire_all()
        attempt = db.get(AssessmentAttempt, assessment_id)
        assert attempt is not None
        _audit(db, attempt, parent, "marking_requested", previous_status, "marking", attempt.marking_version + 1)
        db.commit()
    except IntegrityError:
        fail_ai_operation(ai_reservation.id, provider_called=False)
        db.rollback()
        duplicate = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.marking_request_id == payload.request_id))
        if duplicate and duplicate.id == attempt.id and duplicate.result_json:
            return parent_assessment_detail(assessment_id, db, parent)
        raise HTTPException(status_code=409, detail="Marking request ID was already used") from None

    try:
        result = _validate_result(attempt, mark_revision_answers(_questions(attempt), _stored_answers(attempt)))
    except Exception as error:
        fail_ai_operation(ai_reservation.id, provider_called=True)
        category, status_code, message, retryable = _marking_failure(error)
        try:
            _record_marking_failure(
                db,
                assessment_id=assessment_id,
                request_id=payload.request_id,
                parent=parent,
                category=category,
                retryable=retryable,
            )
        except SQLAlchemyError:
            db.rollback()
            logger.exception(
                "assessment_marking_failure_recovery assessment_id=%s request_id=%s category=database_recovery_failed",
                assessment_id,
                payload.request_id,
            )
        logger.warning(
            "assessment_marking assessment_id=%s request_id=%s outcome=failed category=%s "
            "provider=%s model=%s latency_ms=%s sdk_max_retries=%s retryable=%s exception_type=%s",
            assessment_id,
            payload.request_id,
            category,
            provider,
            model,
            round((perf_counter() - started_at) * 1000),
            settings.openai_retry_count if provider == "openai" else 0,
            retryable,
            type(error).__name__,
        )
        headers = {"Retry-After": "5"} if status_code in {429, 503} and retryable else None
        raise HTTPException(status_code=status_code, detail=message, headers=headers) from None

    db.refresh(attempt)
    attempt.result_json = json.dumps(result, ensure_ascii=False)
    attempt.score = float(result["score"])
    attempt.total_marks = float(result["total_marks"])
    attempt.marking_version += 1
    attempt.marking_completed_at = _utc_now()
    attempt.status = "needs_review"
    _audit(db, attempt, parent, "marking_completed", "marking", "needs_review", attempt.marking_version)
    finalize_ai_operation(
        db, reservation_id=ai_reservation.id,
        operation_type="assessment_marking",
        request_reference=payload.request_id,
        parent_id=parent.id,
        student_id=attempt.student_id,
        metadata={"model": model, "provider": provider, "prompt_version": "assessment-marking-v1"},
        duration_ms=round((perf_counter() - started_at) * 1000),
    )
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        fail_ai_operation(ai_reservation.id, provider_called=True, status="persistence_failed")
        try:
            _record_marking_failure(
                db,
                assessment_id=assessment_id,
                request_id=payload.request_id,
                parent=parent,
                category="database_persistence",
                retryable=True,
            )
        except SQLAlchemyError:
            db.rollback()
            logger.exception(
                "assessment_marking_failure_recovery assessment_id=%s request_id=%s category=database_recovery_failed",
                assessment_id,
                payload.request_id,
            )
        logger.error(
            "assessment_marking assessment_id=%s request_id=%s outcome=failed category=database_persistence "
            "provider=%s model=%s latency_ms=%s exception_type=%s",
            assessment_id,
            payload.request_id,
            provider,
            model,
            round((perf_counter() - started_at) * 1000),
            type(error).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="The AI result could not be saved safely. Your submission is unchanged. Please refresh before retrying.",
            headers={"Retry-After": "5"},
        ) from None
    logger.info(
        "assessment_marking assessment_id=%s request_id=%s outcome=completed provider=%s model=%s "
        "latency_ms=%s sdk_max_retries=%s marking_version=%s",
        assessment_id,
        payload.request_id,
        provider,
        model,
        round((perf_counter() - started_at) * 1000),
        settings.openai_retry_count if provider == "openai" else 0,
        attempt.marking_version,
    )
    return parent_assessment_detail(assessment_id, db, parent)


@router.post("/parent/assessments/{assessment_id}/review", response_model=AssessmentStatusResponse)
def review_parent_assessment(
    assessment_id: int,
    _payload: AssessmentActionRequest,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    attempt, _ = _owned_parent_attempt(db, parent, assessment_id)
    if attempt.status in {"marked", "released"}:
        return {"assessment_id": attempt.id, "status": attempt.status, "message": "Marking review already confirmed."}
    if attempt.status != "needs_review" or not attempt.result_json:
        raise HTTPException(status_code=409, detail="A valid marking result must be reviewed first")
    attempt.status = "marked"
    attempt.reviewed_at = _utc_now()
    attempt.reviewed_by_user_id = parent.id
    _audit(db, attempt, parent, "marking_reviewed", "needs_review", "marked", attempt.marking_version)
    db.commit()
    return {"assessment_id": attempt.id, "status": "marked", "message": "Marking result reviewed and ready for release."}


@router.post("/parent/assessments/{assessment_id}/release", response_model=AssessmentStatusResponse)
def release_parent_assessment(
    assessment_id: int,
    _payload: AssessmentActionRequest,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    attempt, _ = _owned_parent_attempt(db, parent, assessment_id)
    if attempt.status == "released":
        return {"assessment_id": attempt.id, "status": "released", "message": "Results were already released."}
    if attempt.status != "marked" or not attempt.result_json or not attempt.reviewed_at:
        raise HTTPException(status_code=409, detail="Only reviewed, valid marking results can be released")
    attempt.status = "released"
    attempt.released_at = _utc_now()
    attempt.released_by_user_id = parent.id
    _audit(db, attempt, parent, "results_released", "marked", "released", attempt.marking_version)
    assignment = db.scalar(select(Assignment).where(Assignment.assessment_id == attempt.id))
    if assignment:
        if assignment.status != "submitted":
            raise HTTPException(status_code=409, detail="Linked assignment is not ready for completion")
        assignment.status = "completed"
        assignment.completed_at = attempt.released_at
        assignment.updated_at = attempt.released_at
        assignment.version += 1
        assignment_audit(
            db,
            assignment,
            parent,
            "assignment_completed",
            "submitted",
            "completed",
            request_id=_payload.request_id,
            metadata={"assessment_id": attempt.id},
        )
    db.commit()
    return {"assessment_id": attempt.id, "status": "released", "message": "Results released to the learner."}
