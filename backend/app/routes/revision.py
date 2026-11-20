import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..access import ensure_assessment_access, ensure_student_access
from ..config import get_settings
from ..database import get_db
from ..models import AssessmentAttempt, User
from ..schemas import (
    RevisionAnswersResponse,
    RevisionGenerateRequest,
    RevisionGenerateResponse,
    LearnerPracticeAssessment,
    LearnerPracticeGenerateRequest,
    LearnerPracticeOptions,
    RevisionSubmitRequest,
    RevisionSubmitResponse,
)
from ..security import get_current_user, require_learner, require_parent
from ..services.openai_service import generate_revision_questions
from ..services.cbc_curriculum import CBC_STRANDS, CBC_SUBJECTS, DIFFICULTIES, QUESTION_COUNTS, TERMS, options_for_grade, validate_cbc_configuration
from ..services.practice_generation import (
    CURRICULUM_CATALOG_VERSION,
    QUESTION_SCHEMA_VERSION,
    QuestionGenerationError,
    enforce_generation_quota,
    generate_validated_questions,
    generation_parts,
)
from .assessment_workflow import mark_parent_assessment, record_assessment_created
from ..schemas import AssessmentActionRequest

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
    try:
        enforce_generation_quota(db, student.id, settings)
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
        raise
    except QuestionGenerationError as exc:
        if exc.category == "quota_exceeded":
            raise HTTPException(status_code=429, detail="Practice generation limit reached. Please try again later.") from None
        raise HTTPException(status_code=503, detail="Questions could not be generated safely. Please try again.") from None
    except Exception:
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
        enforce_generation_quota(db, student.id, settings)
    except QuestionGenerationError:
        raise HTTPException(status_code=429, detail="Practice generation limit reached. Please try again later.") from None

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
