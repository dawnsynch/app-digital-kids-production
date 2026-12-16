import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Assignment, AssignmentAuditEvent, AssessmentAttempt, Student, User
from ..schemas import (
    AssignmentActionRequest,
    AssignmentCancelRequest,
    AssignmentCreateRequest,
    AssignmentDetail,
    AssignmentOptions,
    AssignmentPage,
    AssignmentUpdateRequest,
)
from ..security import require_parent
from ..services.security_controls import ACADEMIC_PURPOSES, AI_PURPOSE, require_student_consent
from ..services.admin_controls import require_operation_enabled
from ..services.ai_governance import fail_ai_operation, finalize_ai_operation, reserve_ai_operation
from ..services.assignments import (
    as_utc,
    assignment_audit,
    assignment_payload,
    decode_cursor,
    encode_cursor,
    owned_assignment,
    parse_due_local,
    utc_now,
)
from ..services.cbc_curriculum import DIFFICULTIES, QUESTION_COUNTS, TERMS, options_for_grade, validate_cbc_configuration
from ..services.practice_generation import (
    CURRICULUM_CATALOG_VERSION,
    QUESTION_SCHEMA_VERSION,
    QuestionGenerationError,
    enforce_generation_quota,
    generate_validated_questions,
    generation_parts,
)
from .assessment_workflow import record_assessment_created


router = APIRouter(prefix="/parent/assignments", tags=["assignments"])
settings = get_settings()
ASSIGNMENT_STATES = {"draft", "assigned", "started", "submitted", "completed", "cancelled"}


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _owned_student(db: Session, parent: User, student_id: int) -> Student:
    student = db.scalar(select(Student).where(Student.id == student_id, Student.parent_id == parent.id))
    if not student:
        raise HTTPException(status_code=404, detail="Learner not found")
    return student


def _validate_configuration(assignment: Assignment) -> None:
    validate_cbc_configuration(
        grade=assignment.grade,
        term=assignment.term,
        subject=assignment.subject,
        strand=assignment.strand,
        difficulty=assignment.difficulty,
        question_count=assignment.question_count,
        max_questions=settings.max_questions_per_request,
    )


def _same_create_payload(assignment: Assignment, payload: AssignmentCreateRequest, due_at) -> bool:
    title = payload.title or f"{payload.subject}: {payload.strand}"
    return all(
        (
            assignment.student_id == payload.student_id,
            assignment.term == payload.term,
            assignment.subject == payload.subject,
            assignment.strand == payload.strand,
            assignment.difficulty == payload.difficulty,
            assignment.question_count == payload.question_count,
            assignment.title == title,
            assignment.instructions == payload.instructions,
            as_utc(assignment.due_at) == as_utc(due_at),
        )
    )


@router.get("/options", response_model=AssignmentOptions)
def assignment_options(
    response: Response,
    student_id: int = Query(...),
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    student = _owned_student(db, parent, student_id)
    return {
        "learner_id": student.id,
        "learner_name": student.name,
        "grade": student.grade,
        "terms": TERMS,
        "subjects": options_for_grade(student.grade),
        "difficulties": DIFFICULTIES,
        "question_counts": [count for count in QUESTION_COUNTS if count <= settings.max_questions_per_request],
        "display_timezone": settings.tz,
    }


@router.post("", response_model=AssignmentDetail, status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: AssignmentCreateRequest,
    response: Response,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    student = _owned_student(db, parent, payload.student_id)
    due_at = parse_due_local(payload.due_local, payload.due_timezone) if payload.due_local and payload.due_timezone else None
    existing = db.scalar(select(Assignment).where(Assignment.request_id == payload.request_id))
    if existing:
        if existing.parent_id != parent.id or not _same_create_payload(existing, payload, due_at):
            raise HTTPException(status_code=409, detail="Assignment request ID was already used")
        existing_student = _owned_student(db, parent, existing.student_id)
        return assignment_payload(existing, existing_student, detail=True)

    validate_cbc_configuration(
        grade=student.grade,
        term=payload.term,
        subject=payload.subject,
        strand=payload.strand,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        max_questions=settings.max_questions_per_request,
    )
    now = utc_now()
    assignment = Assignment(
        parent_id=parent.id,
        student_id=student.id,
        request_id=payload.request_id,
        title=payload.title or f"{payload.subject}: {payload.strand}",
        instructions=payload.instructions,
        grade=student.grade,
        term=payload.term,
        subject=payload.subject,
        strand=payload.strand,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        status="draft",
        due_at=due_at,
        version=1,
        created_at=now,
        updated_at=now,
    )
    db.add(assignment)
    try:
        db.flush()
        assignment_audit(
            db,
            assignment,
            parent,
            "assignment_created",
            None,
            "draft",
            request_id=payload.request_id,
            metadata={"due_timezone": payload.due_timezone} if payload.due_timezone else None,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(select(Assignment).where(Assignment.request_id == payload.request_id))
        if duplicate and duplicate.parent_id == parent.id and _same_create_payload(duplicate, payload, due_at):
            return assignment_payload(duplicate, student, detail=True)
        raise HTTPException(status_code=409, detail="Assignment request ID was already used") from None
    db.refresh(assignment)
    return assignment_payload(assignment, student, detail=True)


@router.get("", response_model=AssignmentPage)
def list_assignments(
    response: Response,
    student_id: int | None = Query(default=None),
    assignment_status: str | None = Query(default=None, alias="status"),
    subject: str | None = Query(default=None, max_length=120),
    due: str | None = Query(default=None, pattern="^(overdue|upcoming|none)$"),
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    if assignment_status and assignment_status not in ASSIGNMENT_STATES:
        raise HTTPException(status_code=422, detail="Unsupported assignment status filter")
    if student_id is not None:
        _owned_student(db, parent, student_id)
    query = (
        select(Assignment, Student)
        .join(Student, Student.id == Assignment.student_id)
        .where(Assignment.parent_id == parent.id, Student.parent_id == parent.id)
    )
    if student_id is not None:
        query = query.where(Assignment.student_id == student_id)
    if assignment_status:
        query = query.where(Assignment.status == assignment_status)
    if subject:
        query = query.where(Assignment.subject == subject)
    now = utc_now()
    if due == "overdue":
        query = query.where(Assignment.due_at.is_not(None), Assignment.due_at < now, Assignment.status.in_(["assigned", "started"]))
    elif due == "upcoming":
        query = query.where(Assignment.due_at.is_not(None), Assignment.due_at >= now, Assignment.status.in_(["draft", "assigned", "started"]))
    elif due == "none":
        query = query.where(Assignment.due_at.is_(None))
    if cursor:
        cursor_time, cursor_id = decode_cursor(cursor)
        query = query.where(or_(Assignment.updated_at < cursor_time, and_(Assignment.updated_at == cursor_time, Assignment.id < cursor_id)))
    rows = db.execute(query.order_by(Assignment.updated_at.desc(), Assignment.id.desc()).limit(limit + 1)).all()
    has_more = len(rows) > limit
    visible_rows = rows[:limit]
    next_cursor = encode_cursor(visible_rows[-1][0].updated_at, visible_rows[-1][0].id) if has_more else None
    return {
        "items": [assignment_payload(assignment, student, detail=False) for assignment, student in visible_rows],
        "next_cursor": next_cursor,
    }


@router.get("/{assignment_id}", response_model=AssignmentDetail)
def get_assignment(
    assignment_id: int,
    response: Response,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    assignment, student = owned_assignment(db, parent, assignment_id)
    required_purposes = set(ACADEMIC_PURPOSES)
    if settings.live_ai_processing_enabled:
        required_purposes.add(AI_PURPOSE)
    require_student_consent(db, student.id, required_purposes)
    return assignment_payload(assignment, student, detail=True)


@router.patch("/{assignment_id}", response_model=AssignmentDetail)
def update_assignment(
    assignment_id: int,
    payload: AssignmentUpdateRequest,
    response: Response,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    assignment, student = owned_assignment(db, parent, assignment_id)
    if assignment.version != payload.expected_version:
        raise HTTPException(status_code=409, detail="Assignment changed; reload before trying again")
    if assignment.status not in {"draft", "assigned", "started"}:
        raise HTTPException(status_code=409, detail="Assignment cannot be edited in its current state")
    # A successful publication intentionally retains its request ID so replaying
    # that action remains idempotent. Only a draft reservation represents an
    # in-progress publication and must block concurrent edits.
    if assignment.status == "draft" and assignment.publish_request_id:
        raise HTTPException(status_code=409, detail="Assignment publication is already in progress")

    supplied = payload.model_fields_set - {"expected_version", "due_timezone"}
    configuration_fields = {"student_id", "term", "subject", "strand", "difficulty", "question_count"}
    if assignment.status != "draft" and supplied & configuration_fields:
        raise HTTPException(status_code=409, detail="Published assignment configuration cannot be changed")
    if assignment.status == "assigned" and supplied - {"title", "instructions", "due_local", "clear_due_date"}:
        raise HTTPException(status_code=409, detail="Only title, instructions, and due date can be edited after publication")
    if assignment.status == "started" and supplied - {"instructions", "due_local"}:
        raise HTTPException(status_code=409, detail="Only instructions and a due date extension can be edited after start")

    values: dict = {}
    changed_fields: list[str] = []
    old_due = as_utc(assignment.due_at)
    for field in ("term", "subject", "strand", "difficulty", "question_count", "instructions"):
        if field in payload.model_fields_set:
            values[field] = getattr(payload, field)
            changed_fields.append(field)
    if "title" in payload.model_fields_set:
        if not payload.title:
            raise HTTPException(status_code=422, detail="Title cannot be empty")
        values["title"] = payload.title
        changed_fields.append("title")
    if "student_id" in payload.model_fields_set:
        if payload.student_id is None:
            raise HTTPException(status_code=422, detail="Learner cannot be empty")
        student = _owned_student(db, parent, payload.student_id)
        values.update(student_id=student.id, grade=student.grade)
        changed_fields.extend(["student_id", "grade"])
    if payload.clear_due_date:
        if assignment.status == "started":
            raise HTTPException(status_code=409, detail="A started assignment due date can only be extended")
        values["due_at"] = None
        changed_fields.append("due_at")
    elif payload.due_local and payload.due_timezone:
        new_due = parse_due_local(payload.due_local, payload.due_timezone)
        if assignment.status == "started" and old_due is not None and new_due <= old_due:
            raise HTTPException(status_code=409, detail="A started assignment due date can only be extended")
        values["due_at"] = new_due
        changed_fields.append("due_at")

    candidate = {
        "grade": values.get("grade", assignment.grade),
        "term": values.get("term", assignment.term),
        "subject": values.get("subject", assignment.subject),
        "strand": values.get("strand", assignment.strand),
        "difficulty": values.get("difficulty", assignment.difficulty),
        "question_count": values.get("question_count", assignment.question_count),
    }
    validate_cbc_configuration(**candidate, max_questions=settings.max_questions_per_request)
    now = utc_now()
    values.update(version=Assignment.version + 1, updated_at=now)
    changed = db.execute(
        update(Assignment)
        .where(Assignment.id == assignment.id, Assignment.version == payload.expected_version, Assignment.status == assignment.status)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Assignment changed; reload before trying again")
    db.expire_all()
    assignment = db.get(Assignment, assignment_id)
    assert assignment is not None
    event_type = "assignment_due_date_extended" if assignment.status == "started" and changed_fields == ["due_at"] else "assignment_edited"
    metadata = {"changed_fields": sorted(set(changed_fields))}
    if "due_at" in changed_fields:
        metadata.update({"old_due_at": old_due, "new_due_at": as_utc(assignment.due_at), "due_timezone": payload.due_timezone})
    assignment_audit(db, assignment, parent, event_type, assignment.status, assignment.status, metadata=metadata)
    db.commit()
    db.refresh(assignment)
    return assignment_payload(assignment, student, detail=True)


@router.post("/{assignment_id}/publish", response_model=AssignmentDetail)
def publish_assignment(
    assignment_id: int,
    payload: AssignmentActionRequest,
    response: Response,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    assignment, student = owned_assignment(db, parent, assignment_id)
    if assignment.status == "assigned" and assignment.publish_request_id == payload.request_id:
        return assignment_payload(assignment, student, detail=True)
    if assignment.status != "draft" or assignment.version != payload.expected_version:
        raise HTTPException(status_code=409, detail="Assignment changed or cannot be published")
    if assignment.publish_request_id:
        failed_reservation = db.scalar(
            select(AssignmentAuditEvent.id).where(
                AssignmentAuditEvent.assignment_id == assignment.id,
                AssignmentAuditEvent.event_type == "assignment_publish_failed",
                AssignmentAuditEvent.request_id == assignment.publish_request_id,
            )
        )
        reservation_age = utc_now() - as_utc(assignment.updated_at)
        stale_reservation = reservation_age.total_seconds() >= settings.assignment_publish_reservation_timeout_seconds
        if failed_reservation and assignment.publish_request_id == payload.request_id:
            raise HTTPException(status_code=503, detail="Questions could not be generated safely. Start a new publish attempt to retry.")
        if not failed_reservation and not stale_reservation:
            raise HTTPException(status_code=409, detail="Assignment publication is already in progress")
        previous_request_id = assignment.publish_request_id
        assignment.publish_request_id = None
        assignment.updated_at = utc_now()
        assignment_audit(
            db,
            assignment,
            parent,
            "assignment_publish_recovered",
            "draft",
            "draft",
            request_id=payload.request_id,
            metadata={
                "replaced_request_id": previous_request_id,
                "reason": "known_failure" if failed_reservation else "stale_reservation",
            },
        )
        db.commit()
        db.refresh(assignment)
    other = db.scalar(select(Assignment.id).where(Assignment.publish_request_id == payload.request_id, Assignment.id != assignment.id))
    if other:
        raise HTTPException(status_code=409, detail="Publication request ID was already used")
    _validate_configuration(assignment)

    try:
        require_operation_enabled(db, "parent_assignment_generation")
        enforce_generation_quota(db, assignment.student_id, settings, question_count=assignment.question_count)
    except QuestionGenerationError:
        raise HTTPException(status_code=429, detail="Practice generation limit reached. Please try again later.")

    ai_reservation = reserve_ai_operation(
        operation_type="parent_assignment_generation", request_reference=payload.request_id,
        parent_id=parent.id, student_id=assignment.student_id, question_count=assignment.question_count,
    )

    reserved_at = utc_now()
    changed = db.execute(
        update(Assignment)
        .where(
            Assignment.id == assignment.id,
            Assignment.status == "draft",
            Assignment.version == payload.expected_version,
            Assignment.publish_request_id.is_(None),
        )
        .values(publish_request_id=payload.request_id, updated_at=reserved_at)
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        fail_ai_operation(ai_reservation.id, provider_called=False)
        db.rollback()
        raise HTTPException(status_code=409, detail="Assignment publication is already in progress")
    db.expire_all()
    assignment = db.get(Assignment, assignment.id)
    assert assignment is not None
    assignment_audit(db, assignment, parent, "assignment_publish_requested", "draft", "draft", request_id=payload.request_id)
    try:
        db.commit()
    except IntegrityError:
        fail_ai_operation(ai_reservation.id, provider_called=False)
        db.rollback()
        raise HTTPException(status_code=409, detail="Publication request ID was already used") from None

    try:
        generated = generate_validated_questions(
            grade=assignment.grade,
            term=assignment.term,
            subject=assignment.subject,
            strand=assignment.strand,
            difficulty=assignment.difficulty,
            count=assignment.question_count,
            settings_override=settings,
        )
        questions, metadata = generation_parts(generated)
    except Exception as exc:
        fail_ai_operation(ai_reservation.id, provider_called=True)
        db.rollback()
        assignment = db.get(Assignment, assignment_id)
        if assignment and assignment.status == "draft" and assignment.publish_request_id == payload.request_id:
            assignment.updated_at = utc_now()
            assignment_audit(
                db,
                assignment,
                parent,
                "assignment_publish_failed",
                "draft",
                "draft",
                request_id=payload.request_id,
                metadata={"failure_category": getattr(exc, "category", "generation_unavailable")},
            )
            db.commit()
        raise HTTPException(status_code=503, detail="Questions could not be generated safely. Please try again.") from None

    assignment = db.get(Assignment, assignment_id)
    if not assignment or assignment.status != "draft" or assignment.publish_request_id != payload.request_id or assignment.version != payload.expected_version:
        db.rollback()
        raise HTTPException(status_code=409, detail="Assignment changed during publication")
    attempt_request_id = "ap_" + hashlib.sha256(f"{assignment.id}:{payload.request_id}".encode()).hexdigest()[:61]
    attempt = AssessmentAttempt(
        student_id=assignment.student_id,
        grade=assignment.grade,
        term=assignment.term,
        subject=assignment.subject,
        topic=assignment.strand,
        difficulty=assignment.difficulty,
        question_count=assignment.question_count,
        questions_json=json.dumps(questions, ensure_ascii=False),
        question_schema_version=QUESTION_SCHEMA_VERSION,
        curriculum_catalog_version=CURRICULUM_CATALOG_VERSION,
        generation_metadata_json=json.dumps(metadata),
        quality_status="accepted",
        generated_at=utc_now(),
        request_id=attempt_request_id,
        status="ready",
    )
    now = utc_now()
    db.add(attempt)
    try:
        db.flush()
        record_assessment_created(db, attempt, parent)
        finalize_ai_operation(
            db, reservation_id=ai_reservation.id, operation_type="parent_assignment_generation",
            request_reference=payload.request_id, parent_id=parent.id,
            student_id=assignment.student_id, metadata=metadata,
        )
        assignment.assessment_id = attempt.id
        assignment.status = "assigned"
        assignment.published_at = now
        assignment.updated_at = now
        assignment.version += 1
        assignment_audit(
            db,
            assignment,
            parent,
            "assignment_published",
            "draft",
            "assigned",
            request_id=payload.request_id,
            metadata={"assessment_id": attempt.id},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        current, current_student = owned_assignment(db, parent, assignment_id)
        if current.status == "assigned" and current.publish_request_id == payload.request_id and current.assessment_id:
            return assignment_payload(current, current_student, detail=True)
        raise HTTPException(status_code=409, detail="Assignment publication conflicted with another request") from None
    db.refresh(assignment)
    return assignment_payload(assignment, student, detail=True)


@router.post("/{assignment_id}/cancel", response_model=AssignmentDetail)
def cancel_assignment(
    assignment_id: int,
    payload: AssignmentCancelRequest,
    response: Response,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    _no_store(response)
    assignment, student = owned_assignment(db, parent, assignment_id)
    if assignment.status == "cancelled" and assignment.cancel_request_id == payload.request_id:
        return assignment_payload(assignment, student, detail=True)
    if assignment.version != payload.expected_version or assignment.status not in {"draft", "assigned", "started"}:
        raise HTTPException(status_code=409, detail="Assignment cannot be cancelled after submission or after it changed")
    if assignment.publish_request_id and assignment.status == "draft":
        raise HTTPException(status_code=409, detail="Assignment publication is already in progress")
    other = db.scalar(select(Assignment.id).where(Assignment.cancel_request_id == payload.request_id, Assignment.id != assignment.id))
    if other:
        raise HTTPException(status_code=409, detail="Cancellation request ID was already used")
    if assignment.assessment and (assignment.assessment.status != "ready" or assignment.assessment.student_answers_json):
        raise HTTPException(status_code=409, detail="Submitted work cannot be cancelled")
    previous_status = assignment.status
    now = utc_now()
    changed = db.execute(
        update(Assignment)
        .where(
            Assignment.id == assignment.id,
            Assignment.version == payload.expected_version,
            Assignment.status.in_(["draft", "assigned", "started"]),
        )
        .values(
            status="cancelled",
            cancelled_at=now,
            cancelled_by_user_id=parent.id,
            cancel_request_id=payload.request_id,
            updated_at=now,
            version=Assignment.version + 1,
        )
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Assignment changed; reload before trying again")
    db.expire_all()
    assignment = db.get(Assignment, assignment_id)
    assert assignment is not None
    assignment_audit(
        db,
        assignment,
        parent,
        "assignment_cancelled",
        previous_status,
        "cancelled",
        request_id=payload.request_id,
        metadata={"reason_provided": True} if payload.reason else None,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cancellation request ID was already used") from None
    db.refresh(assignment)
    return assignment_payload(assignment, student, detail=True)
