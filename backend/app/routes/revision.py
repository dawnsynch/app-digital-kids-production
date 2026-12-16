import base64
import hashlib
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import String, and_, cast, func, literal, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..access import ensure_assessment_access, ensure_student_access
from ..config import get_settings
from ..database import get_db
from ..models import AssessmentAttempt, LearningInteraction, User
from ..schemas import (
    AssessmentActionRequest,
    LearnerPracticeAssessment,
    LearnerPracticeGenerateRequest,
    LearnerPracticeOptions,
    LearningLessonResponse,
    LearningLibraryPage,
    LearningPackageGenerateRequest,
    RevisionAnswersResponse,
    RevisionGenerateRequest,
    RevisionGenerateResponse,
    RevisionSubmitRequest,
    RevisionSubmitResponse,
)
from ..security import get_current_user, require_learner, require_parent
from ..services.cbc_curriculum import (
    CBC_SUBJECTS,
    DIFFICULTIES,
    QUESTION_COUNTS,
    TERMS,
    options_for_grade,
    subject_record_by_id,
    validate_cbc_configuration,
    verified_curriculum_context,
)
from ..services.learning_generation import (
    generate_validated_learning_package,
    validate_topic,
)
from ..services.openai_service import generate_revision_questions
from ..services.admin_controls import require_operation_enabled
from ..services.ai_governance import fail_ai_operation, finalize_ai_operation, reserve_ai_operation
from ..services.security_controls import ACADEMIC_PURPOSES, AI_PURPOSE, require_student_consent
from ..services.practice_generation import (
    CURRICULUM_CATALOG_VERSION,
    QUESTION_SCHEMA_VERSION,
    QuestionGenerationError,
    enforce_generation_quota,
    generate_validated_questions,
    generation_parts,
)
from .assessment_workflow import mark_parent_assessment, record_assessment_created

router = APIRouter(prefix="/revision", tags=["revision"])
settings = get_settings()

@router.get("/options")
def revision_options(current_user: User = Depends(get_current_user)):
    return {
        "grades": [5, 6, 7],
        "terms": TERMS,
        "subjects": CBC_SUBJECTS,
        "difficulty": DIFFICULTIES,
    }


@router.post("/generate", response_model=RevisionGenerateResponse)
def generate_revision(
    payload: RevisionGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_parent),
):
    student = ensure_student_access(db, current_user, payload.student_id)
    required_purposes = set(ACADEMIC_PURPOSES)
    if settings.live_ai_processing_enabled:
        required_purposes.add(AI_PURPOSE)
    require_student_consent(db, student.id, required_purposes)
    require_operation_enabled(db, "academic_ai")
    request_reference = f"legacy-revision:{uuid4().hex}"
    reservation = reserve_ai_operation(
        operation_type="academic_question_generation", request_reference=request_reference,
        parent_id=current_user.id, student_id=student.id, question_count=payload.question_count,
    )
    try:
        enforce_generation_quota(db, student.id, settings, question_count=payload.question_count)
        generated = generate_validated_questions(
            grade=student.grade,
            term=payload.term,
            subject=payload.subject,
            strand=payload.topic,
            difficulty=payload.difficulty,
            count=payload.question_count,
            generator=generate_revision_questions,
            settings_override=settings,
            # Keep the legacy Streamlit/API count contract while applying the
            # same subject, strand and output-quality validation pipeline.
            allowed_question_counts=list(range(1, settings.max_questions_per_request + 1)),
        )
        questions, metadata = generation_parts(generated)
    except HTTPException:
        fail_ai_operation(reservation.id, provider_called=True)
        raise
    except QuestionGenerationError as exc:
        fail_ai_operation(reservation.id, provider_called=True)
        if exc.category == "quota_exceeded":
            raise HTTPException(status_code=429, detail="Practice generation limit reached. Please try again later.") from None
        raise HTTPException(status_code=503, detail="Questions could not be generated safely. Please try again.") from None
    except Exception:
        fail_ai_operation(reservation.id, provider_called=True)
        raise HTTPException(status_code=503, detail="Questions could not be generated safely. Please try again.") from None

    attempt = AssessmentAttempt(
        student_id=student.id,
        grade=student.grade,
        term=payload.term,
        subject=payload.subject,
        topic=payload.topic,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        questions_json=json.dumps(questions, ensure_ascii=False),
        question_schema_version=QUESTION_SCHEMA_VERSION,
        curriculum_catalog_version=CURRICULUM_CATALOG_VERSION,
        generation_metadata_json=json.dumps(metadata),
        quality_status="accepted",
        generated_at=datetime.now(timezone.utc),
    )
    db.add(attempt)
    db.flush()
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="academic_question_generation",
        request_reference=request_reference, parent_id=current_user.id, student_id=student.id, metadata=metadata,
    )
    db.commit()
    db.refresh(attempt)
    record_assessment_created(db, attempt, current_user, "created")
    db.commit()

    return {
        "assessment_id": attempt.id,
        "student_id": student.id,
        "grade": student.grade,
        "term": payload.term,
        "subject": payload.subject,
        "topic": payload.topic,
        "difficulty": payload.difficulty,
        "questions": questions,
    }


@router.post("/answers", response_model=RevisionAnswersResponse)
def save_revision_answers(
    payload: RevisionSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_assessment_access(db, current_user, payload.assessment_id)
    raise HTTPException(status_code=409, detail="Use the idempotent learner assessment submission endpoint")


@router.get("/learner/options", response_model=LearnerPracticeOptions)
def learner_practice_options(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    student = ensure_student_access(db, current_user, current_user.student_id or 0)
    return {
        "learner_name": student.name,
        "grade": student.grade,
        "terms": TERMS,
        "subjects": options_for_grade(student.grade),
        "difficulty": DIFFICULTIES,
        "question_counts": QUESTION_COUNTS,
    }


def _learner_assessment_payload(attempt: AssessmentAttempt) -> dict:
    questions = json.loads(attempt.questions_json)
    safe_questions = [
        {
            "id": item["id"],
            "question": item["question"],
            "marks": item.get("marks", 1),
            "skill_tested": item.get("skill_tested", "CBC practice"),
            "question_type": "text",
        }
        for item in questions
        if isinstance(item, dict) and isinstance(item.get("id"), int) and isinstance(item.get("question"), str)
    ]
    if len(safe_questions) != attempt.question_count:
        raise HTTPException(status_code=503, detail="The generated practice content is unavailable. Please try again.")
    return {
        "assessment_id": attempt.id,
        "grade": attempt.grade,
        "term": attempt.term,
        "subject": attempt.subject,
        "strand": attempt.topic,
        "difficulty": attempt.difficulty,
        "status": attempt.status,
        "questions": safe_questions,
        "answers": json.loads(attempt.student_answers_json) if attempt.student_answers_json else None,
        "submitted_at": attempt.submitted_at,
    }


def _lesson_interaction(db: Session, student_id: int, assessment_id: int) -> LearningInteraction | None:
    return db.scalar(select(LearningInteraction).where(
        LearningInteraction.student_id == student_id,
        LearningInteraction.module_name == "ai_learning",
        LearningInteraction.category == f"assessment:{assessment_id}",
    ))


def _learning_lesson_payload(attempt: AssessmentAttempt, interaction: LearningInteraction) -> dict:
    content = json.loads(interaction.content_json or "{}")
    safe_assessment = _learner_assessment_payload(attempt)
    return {
        "assessment_id": attempt.id,
        "generation_mode": content["generation_mode"],
        "grade": attempt.grade,
        "term": attempt.term,
        "subject_id": content["subject_id"],
        "subject": attempt.subject,
        "topic": attempt.topic,
        "difficulty": attempt.difficulty,
        "lesson_title": content["lesson_title"],
        "objectives": content["objectives"],
        "explanation": content["explanation"],
        "key_concepts": content["key_concepts"],
        "worked_examples": content["worked_examples"],
        "curriculum_provenance": content.get("curriculum_provenance"),
        "questions": safe_assessment["questions"],
        "practice_path": f"/learner/practice/{attempt.id}",
    }


LEARNING_LIBRARY_STATUSES = {
    "ready", "submitted", "marking", "marking_failed", "needs_review", "marked", "released",
}


def _learning_library_actions(attempt: AssessmentAttempt) -> list[str]:
    actions = ["open_lesson"]
    if attempt.status == "ready":
        actions.append("resume_practice")
    elif attempt.status == "released" and attempt.released_at:
        actions.append("view_feedback")
    elif attempt.status in LEARNING_LIBRARY_STATUSES:
        actions.append("view_submission")
    return actions


def _library_filter_signature(
    subject: str | None, topic: str | None, assessment_status: str | None, order: str,
) -> str:
    filters = {"subject": subject or "", "topic": topic or "", "status": assessment_status or "", "order": order}
    return hashlib.sha256(json.dumps(filters, sort_keys=True).encode()).hexdigest()[:16]


def _encode_library_cursor(
    created_at: datetime, interaction_id: int, order: str, filter_signature: str,
) -> str:
    payload = {
        "v": 1, "created_at": created_at.isoformat(), "id": interaction_id,
        "order": order, "filters": filter_signature,
    }
    return base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")


def _decode_library_cursor(cursor: str, order: str, filter_signature: str) -> tuple[datetime, int]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        created_at = datetime.fromisoformat(payload["created_at"])
        interaction_id = int(payload["id"])
        if (
            payload.get("v") != 1 or payload.get("order") != order
            or payload.get("filters") != filter_signature or interaction_id < 1
        ):
            raise ValueError
        return created_at, interaction_id
    except (KeyError, TypeError, ValueError, json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=422, detail="Invalid learning library cursor") from None


def _learning_library_item(attempt: AssessmentAttempt, interaction: LearningInteraction) -> dict:
    try:
        content = json.loads(interaction.content_json or "{}")
        generation_mode = content["generation_mode"]
        subject_id = content["subject_id"]
        lesson_title = content["lesson_title"]
        if generation_mode not in {"general", "cbc_aligned"}:
            raise ValueError
        if not all(isinstance(value, str) and value for value in (subject_id, lesson_title)):
            raise ValueError
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="Stored learning content is unavailable") from None
    feedback_available = attempt.status == "released" and attempt.released_at is not None
    return {
        "assessment_id": attempt.id,
        "lesson_title": lesson_title,
        "subject_id": subject_id,
        "subject": attempt.subject,
        "topic": attempt.topic,
        "grade": attempt.grade,
        "difficulty": attempt.difficulty,
        "generation_mode": generation_mode,
        "created_at": interaction.created_at,
        "assessment_status": attempt.status,
        "practice_status": attempt.status,
        "feedback_available": feedback_available,
        "allowed_actions": _learning_library_actions(attempt),
        "lesson_path": f"/learner/learn/{attempt.id}",
        "practice_path": f"/learner/practice/{attempt.id}",
    }


@router.post("/learner/lessons", response_model=LearningLessonResponse)
def generate_learner_lesson(
    payload: LearningPackageGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    student = ensure_student_access(db, current_user, current_user.student_id or 0)
    request_data = payload.model_dump()
    fingerprint = hashlib.sha256(json.dumps(request_data, sort_keys=True).encode()).hexdigest()
    existing = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.request_id == payload.request_id))
    if existing:
        if existing.student_id != student.id:
            raise HTTPException(status_code=409, detail="Request identifier is already in use")
        metadata = json.loads(existing.generation_metadata_json or "{}")
        if metadata.get("request_fingerprint") != fingerprint:
            raise HTTPException(status_code=409, detail="Request identifier was already used with different learning options")
        interaction = _lesson_interaction(db, student.id, existing.id)
        if existing.status == "created" or interaction is None:
            raise HTTPException(status_code=409, detail="This learning package is already being prepared")
        return _learning_lesson_payload(existing, interaction)

    subject = subject_record_by_id(student.grade, payload.subject_id)
    topic = validate_topic(payload.topic)
    curriculum_context = None
    if payload.generation_mode == "cbc_aligned":
        if not payload.strand_id or not payload.sub_strand_id:
            raise HTTPException(status_code=400, detail="CBC-aligned learning requires a verified strand and sub-strand")
        curriculum_context = verified_curriculum_context(
            grade=student.grade, subject_id=payload.subject_id, strand_id=payload.strand_id,
            sub_strand_id=payload.sub_strand_id, objective_id=payload.objective_id,
        )
        topic = curriculum_context["sub_strand"]
    try:
        require_operation_enabled(db, "academic_ai")
        enforce_generation_quota(db, student.id, settings, question_count=payload.question_count)
    except QuestionGenerationError:
        raise HTTPException(status_code=429, detail="Learning generation limit reached. Please try again later.") from None

    reservation = reserve_ai_operation(
        operation_type="academic_lesson_generation", request_reference=payload.request_id,
        parent_id=current_user.parent_id or 0, student_id=student.id, question_count=payload.question_count,
    )

    attempt = AssessmentAttempt(
        student_id=student.id, grade=student.grade, term=payload.term, subject=subject["name"], topic=topic,
        difficulty=payload.difficulty, question_count=payload.question_count, questions_json="[]",
        request_id=payload.request_id, status="created",
        generation_metadata_json=json.dumps({"request_fingerprint": fingerprint, "generation_mode": payload.generation_mode}),
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This learning package is already being prepared") from None

    try:
        generated = generate_validated_learning_package(
            generation_mode=payload.generation_mode, grade=student.grade, subject_id=payload.subject_id,
            topic=payload.topic, difficulty=payload.difficulty, count=payload.question_count,
            learning_objective=payload.learning_objective, strand_id=payload.strand_id,
            sub_strand_id=payload.sub_strand_id, objective_id=payload.objective_id, language=payload.language,
            settings_override=settings,
        )
    except HTTPException:
        fail_ai_operation(reservation.id, provider_called=True)
        db.delete(attempt)
        db.commit()
        raise
    except Exception:
        fail_ai_operation(reservation.id, provider_called=True)
        db.delete(attempt)
        db.commit()
        raise HTTPException(status_code=503, detail="Learning content could not be generated safely. Please try again.") from None

    metadata = {**generated.metadata, "request_fingerprint": fingerprint}
    attempt.subject = generated.subject["name"]
    attempt.topic = generated.topic
    attempt.questions_json = json.dumps(generated.questions, ensure_ascii=False)
    attempt.question_schema_version = QUESTION_SCHEMA_VERSION
    attempt.curriculum_catalog_version = CURRICULUM_CATALOG_VERSION if generated.curriculum_context else None
    attempt.curriculum_objective_id = (generated.curriculum_context or {}).get("objective_id")
    attempt.generation_metadata_json = json.dumps(metadata)
    attempt.quality_status = "accepted"
    attempt.generated_at = datetime.now(timezone.utc)
    attempt.status = "ready"
    content = {
        "generation_mode": payload.generation_mode, "subject_id": generated.subject["id"],
        **generated.lesson, "curriculum_provenance": generated.curriculum_context,
    }
    interaction = LearningInteraction(
        student_id=student.id, user_id=current_user.id, module_name="ai_learning",
        category=f"assessment:{attempt.id}", topic=generated.topic, title=generated.lesson["lesson_title"],
        content_json=json.dumps(content, ensure_ascii=False),
        assignment_json=json.dumps({"assessment_id": attempt.id}), status="generated",
    )
    db.add(interaction)
    record_assessment_created(db, attempt, current_user)
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="academic_lesson_generation",
        request_reference=payload.request_id, parent_id=current_user.parent_id or 0,
        student_id=student.id, metadata=metadata,
    )
    db.commit()
    db.refresh(attempt)
    return _learning_lesson_payload(attempt, interaction)


@router.get("/learner/lessons", response_model=LearningLibraryPage)
def get_learner_lesson_library(
    subject: str | None = Query(default=None, min_length=2, max_length=120),
    topic: str | None = Query(default=None, min_length=2, max_length=120),
    assessment_status: Literal[
        "ready", "submitted", "marking", "marking_failed", "needs_review", "marked", "released",
    ] | None = Query(default=None, alias="status"),
    order: Literal["newest", "oldest"] = "newest",
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=8, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    student_id = current_user.student_id or 0
    normalized_subject = subject.strip() if subject else None
    normalized_topic = topic.strip() if topic else None
    if subject is not None and (not normalized_subject or len(normalized_subject) < 2):
        raise HTTPException(status_code=422, detail="Subject filter must contain at least 2 characters")
    if topic is not None and (not normalized_topic or len(normalized_topic) < 2):
        raise HTTPException(status_code=422, detail="Topic search must contain at least 2 characters")

    linked_assessment = LearningInteraction.category == literal("assessment:") + cast(AssessmentAttempt.id, String)
    query = (
        select(LearningInteraction, AssessmentAttempt)
        .join(AssessmentAttempt, linked_assessment)
        .where(
            LearningInteraction.student_id == student_id,
            AssessmentAttempt.student_id == student_id,
            LearningInteraction.module_name == "ai_learning",
            AssessmentAttempt.status.in_(LEARNING_LIBRARY_STATUSES),
        )
    )
    if normalized_subject:
        query = query.where(AssessmentAttempt.subject == normalized_subject)
    if normalized_topic:
        query = query.where(func.lower(AssessmentAttempt.topic).contains(normalized_topic.lower(), autoescape=True))
    if assessment_status:
        query = query.where(AssessmentAttempt.status == assessment_status)

    signature = _library_filter_signature(normalized_subject, normalized_topic, assessment_status, order)
    if cursor:
        cursor_time, cursor_id = _decode_library_cursor(cursor, order, signature)
        if order == "newest":
            query = query.where(or_(
                LearningInteraction.created_at < cursor_time,
                and_(LearningInteraction.created_at == cursor_time, LearningInteraction.id < cursor_id),
            ))
        else:
            query = query.where(or_(
                LearningInteraction.created_at > cursor_time,
                and_(LearningInteraction.created_at == cursor_time, LearningInteraction.id > cursor_id),
            ))

    ordering = (
        (LearningInteraction.created_at.desc(), LearningInteraction.id.desc())
        if order == "newest"
        else (LearningInteraction.created_at.asc(), LearningInteraction.id.asc())
    )
    rows = db.execute(query.order_by(*ordering).limit(limit + 1)).all()
    visible = rows[:limit]
    next_cursor = None
    if len(rows) > limit and visible:
        last_interaction = visible[-1][0]
        next_cursor = _encode_library_cursor(last_interaction.created_at, last_interaction.id, order, signature)
    return {
        "items": [_learning_library_item(attempt, interaction) for interaction, attempt in visible],
        "next_cursor": next_cursor,
    }


@router.get("/learner/lessons/{assessment_id}", response_model=LearningLessonResponse)
def get_learner_lesson(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    attempt = db.scalar(select(AssessmentAttempt).where(
        AssessmentAttempt.id == assessment_id,
        AssessmentAttempt.student_id == (current_user.student_id or 0),
    ))
    if attempt is None:
        raise HTTPException(status_code=404, detail="Learning lesson not found")
    interaction = _lesson_interaction(db, attempt.student_id, assessment_id)
    if interaction is None:
        raise HTTPException(status_code=404, detail="Learning lesson not found")
    return _learning_lesson_payload(attempt, interaction)


@router.post("/learner/generate", response_model=LearnerPracticeAssessment)
def generate_learner_practice(
    payload: LearnerPracticeGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    student = ensure_student_access(db, current_user, current_user.student_id or 0)
    existing = db.scalar(
        select(AssessmentAttempt).where(
            AssessmentAttempt.student_id == student.id,
            AssessmentAttempt.request_id == payload.request_id,
        )
    )
    if existing:
        if existing.status == "created":
            raise HTTPException(status_code=409, detail="This practice is already being prepared")
        return _learner_assessment_payload(existing)

    validate_cbc_configuration(
        grade=student.grade,
        term=payload.term,
        subject=payload.subject,
        strand=payload.strand,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        max_questions=settings.max_questions_per_request,
    )

    try:
        require_operation_enabled(db, "learner_practice")
        enforce_generation_quota(db, student.id, settings, question_count=payload.question_count)
    except QuestionGenerationError:
        raise HTTPException(status_code=429, detail="Practice generation limit reached. Please try again later.") from None

    reservation = reserve_ai_operation(
        operation_type="practice_question_generation", request_reference=payload.request_id,
        parent_id=current_user.parent_id or 0, student_id=student.id, question_count=payload.question_count,
    )

    attempt = AssessmentAttempt(
        student_id=student.id,
        grade=student.grade,
        term=payload.term,
        subject=payload.subject,
        topic=payload.strand,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        questions_json="[]",
        request_id=payload.request_id,
        status="created",
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.request_id == payload.request_id))
        if duplicate and duplicate.student_id == student.id and duplicate.status == "ready":
            return _learner_assessment_payload(duplicate)
        raise HTTPException(status_code=409, detail="This practice is already being prepared") from None

    try:
        generated = generate_validated_questions(
            grade=student.grade,
            term=payload.term,
            subject=payload.subject,
            strand=payload.strand,
            difficulty=payload.difficulty,
            count=payload.question_count,
            generator=generate_revision_questions,
            settings_override=settings,
        )
        questions, metadata = generation_parts(generated)
    except Exception:
        fail_ai_operation(reservation.id, provider_called=True)
        # Provider/network diagnostics stay server-side; learners receive stable safe copy.
        db.delete(attempt)
        db.commit()
        raise HTTPException(status_code=503, detail="Questions could not be generated safely. Please try again.") from None

    attempt.questions_json = json.dumps(questions, ensure_ascii=False)
    attempt.question_schema_version = QUESTION_SCHEMA_VERSION
    attempt.curriculum_catalog_version = CURRICULUM_CATALOG_VERSION
    attempt.generation_metadata_json = json.dumps(metadata)
    attempt.quality_status = "accepted"
    attempt.generated_at = datetime.now(timezone.utc)
    attempt.status = "ready"
    db.add(attempt)
    record_assessment_created(db, attempt, current_user)
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="practice_question_generation",
        request_reference=payload.request_id, parent_id=current_user.parent_id or 0,
        student_id=student.id, metadata=metadata,
    )
    db.commit()
    db.refresh(attempt)
    return _learner_assessment_payload(attempt)


@router.get("/learner/{assessment_id}", response_model=LearnerPracticeAssessment)
def get_learner_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    attempt = ensure_assessment_access(db, current_user, assessment_id)
    return _learner_assessment_payload(attempt)


@router.get("/{assessment_id}")
def get_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_parent),
):
    attempt = ensure_assessment_access(db, current_user, assessment_id)
    return {
        "assessment_id": attempt.id,
        "student_id": attempt.student_id,
        "grade": attempt.grade,
        "term": attempt.term,
        "subject": attempt.subject,
        "topic": attempt.topic,
        "difficulty": attempt.difficulty,
        "questions": json.loads(attempt.questions_json),
        "answers": json.loads(attempt.student_answers_json) if attempt.student_answers_json else None,
        "result": json.loads(attempt.result_json) if attempt.result_json else None,
    }


@router.post("/submit", response_model=RevisionSubmitResponse)
def submit_revision(
    payload: RevisionSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_parent),
):
    attempt = ensure_assessment_access(db, current_user, payload.assessment_id)
    if attempt.status not in {"submitted", "marking", "marking_failed", "needs_review", "marked", "released"}:
        raise HTTPException(status_code=409, detail="Assessment must be submitted by the learner before marking")
    stored = json.loads(attempt.student_answers_json or "[]")
    supplied = [item.model_dump() for item in payload.answers]
    if supplied != stored:
        raise HTTPException(status_code=409, detail="Marking must use the locked submitted answer snapshot")
    detail = mark_parent_assessment(
        attempt.id,
        AssessmentActionRequest(request_id=f"legacy_marking_{attempt.id}_{attempt.submission_version}_request"),
        db,
        current_user,
    )
    result = detail.get("result")
    if not result:
        raise HTTPException(status_code=503, detail="Marking result is unavailable")
    return result
