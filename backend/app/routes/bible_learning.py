from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import String, cast, literal, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..access import ensure_student_access
from ..config import get_settings
from ..database import get_db
from ..models import AssessmentAttempt, LearningInteraction, User
from ..schemas import (
    BibleLearningGenerateRequest,
    BibleLearningLessonResponse,
    BibleLearningLibraryPage,
)
from ..security import require_learner
from ..services.security_controls import BIBLE_PURPOSE, require_student_consent
from ..services.bible_catalog import (
    BIBLE_CATALOG_VERSION,
    bible_options_for_grade,
    bible_topic,
)
from ..services.bible_generation import generate_validated_bible_package
from ..services.admin_controls import require_operation_enabled
from ..services.ai_governance import fail_ai_operation, finalize_ai_operation, reserve_ai_operation
from ..services.practice_generation import (
    QUESTION_SCHEMA_VERSION,
    QuestionGenerationError,
    enforce_generation_quota,
)
from .assessment_workflow import record_assessment_created

router = APIRouter(prefix="/bible-learning", tags=["bible-learning"])
settings = get_settings()
logger = logging.getLogger(__name__)
_VISIBLE_STATUSES = {"ready", "submitted", "marking", "marking_failed", "needs_review", "marked", "released"}


def _interaction(db: Session, student_id: int, assessment_id: int) -> LearningInteraction | None:
    return db.scalar(select(LearningInteraction).where(
        LearningInteraction.student_id == student_id,
        LearningInteraction.module_name == "bible_learning",
        LearningInteraction.category == f"assessment:{assessment_id}",
    ))


def _safe_questions(attempt: AssessmentAttempt) -> list[dict]:
    try:
        questions = json.loads(attempt.questions_json)
        safe = [{
            "id": item["id"], "question": item["question"], "marks": item.get("marks", 1),
            "skill_tested": item.get("skill_tested", "Bible knowledge and comprehension"), "question_type": "text",
        } for item in questions]
    except (KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="Stored Bible Learning content is unavailable") from None
    if len(safe) != attempt.question_count:
        raise HTTPException(status_code=503, detail="Stored Bible Learning content is unavailable")
    return safe


def _lesson_payload(attempt: AssessmentAttempt, interaction: LearningInteraction) -> dict:
    try:
        content = json.loads(interaction.content_json or "{}")
        required = (
            "category_id", "category", "topic_id", "lesson_title", "objectives", "scripture_references",
            "scripture_summary", "story_or_explanation", "spiritual_lessons", "practical_examples",
            "reflection_questions",
        )
        if any(key not in content for key in required):
            raise ValueError
    except (TypeError, ValueError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="Stored Bible Learning content is unavailable") from None
    return {
        "assessment_id": attempt.id,
        "catalog_version": content.get("catalog_version", BIBLE_CATALOG_VERSION),
        "category_id": content["category_id"],
        "category": content["category"],
        "topic_id": content["topic_id"],
        "topic": attempt.topic,
        "grade": attempt.grade,
        "difficulty": attempt.difficulty,
        "lesson_title": content["lesson_title"],
        "objectives": content["objectives"],
        "scripture_references": content["scripture_references"],
        "scripture_summary": content["scripture_summary"],
        "scripture_text_policy": "references_and_paraphrases_only",
        "story_or_explanation": content["story_or_explanation"],
        "spiritual_lessons": content["spiritual_lessons"],
        "practical_examples": content["practical_examples"],
        "reflection_questions": content["reflection_questions"],
        "questions": _safe_questions(attempt),
        "quiz_path": f"/learner/practice/{attempt.id}",
    }


def _actions(attempt: AssessmentAttempt) -> list[str]:
    actions = ["open_lesson"]
    if attempt.status == "ready":
        actions.append("resume_practice")
    elif attempt.status == "released" and attempt.released_at:
        actions.append("view_feedback")
    else:
        actions.append("view_submission")
    return actions


@router.get("/learner/options")
def get_bible_learning_options(
    db: Session = Depends(get_db), current_user: User = Depends(require_learner),
):
    student = ensure_student_access(db, current_user, current_user.student_id or 0)
    return {"learner_name": student.name, "grade": student.grade, **bible_options_for_grade(student.grade)}


@router.post("/learner/lessons", response_model=BibleLearningLessonResponse)
def generate_bible_lesson(
    payload: BibleLearningGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    student = ensure_student_access(db, current_user, current_user.student_id or 0)
    require_student_consent(db, student.id, {BIBLE_PURPOSE})
    topic = bible_topic(payload.category_id, payload.topic_id, student.grade)
    fingerprint = hashlib.sha256(json.dumps(payload.model_dump(), sort_keys=True).encode()).hexdigest()
    existing = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.request_id == payload.request_id))
    if existing:
        if existing.student_id != student.id:
            raise HTTPException(status_code=409, detail="Request identifier is already in use")
        metadata = json.loads(existing.generation_metadata_json or "{}")
        if metadata.get("request_fingerprint") != fingerprint:
            raise HTTPException(status_code=409, detail="Request identifier was already used with different Bible Learning options")
        interaction = _interaction(db, student.id, existing.id)
        if existing.status == "created" or interaction is None:
            logger.info("bible_generation request_id=%s assessment_id=%s outcome=in_progress replay=true", payload.request_id, existing.id)
            raise HTTPException(status_code=409, detail="This Bible lesson is already being prepared")
        logger.info(
            "bible_generation request_id=%s assessment_id=%s outcome=accepted replay=true provider=%s model=%s",
            payload.request_id, existing.id, metadata.get("provider", "unknown"), metadata.get("model", "unknown"),
        )
        return _lesson_payload(existing, interaction)

    try:
        require_operation_enabled(db, "bible_ai")
        enforce_generation_quota(db, student.id, settings, question_count=payload.question_count)
    except QuestionGenerationError:
        raise HTTPException(status_code=429, detail="Bible Learning generation limit reached. Please try again later.") from None

    reservation = reserve_ai_operation(
        operation_type="bible_lesson_generation", request_reference=payload.request_id,
        parent_id=current_user.parent_id or 0, student_id=student.id, question_count=payload.question_count,
    )

    # AssessmentAttempt.term is retained for compatibility with the existing
    # workflow. Bible Learning is not presented as CBC or term-aligned.
    attempt = AssessmentAttempt(
        student_id=student.id, grade=student.grade, term=1, subject="Bible Learning", topic=topic["title"],
        difficulty=payload.difficulty, question_count=payload.question_count, questions_json="[]",
        request_id=payload.request_id, status="created",
        generation_metadata_json=json.dumps({"request_fingerprint": fingerprint, "domain": "bible_learning"}),
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This Bible lesson is already being prepared") from None

    try:
        generated = generate_validated_bible_package(
            grade=student.grade, topic=topic, difficulty=payload.difficulty,
            count=payload.question_count, settings_override=settings,
        )
    except Exception as exc:
        fail_ai_operation(reservation.id, provider_called=True)
        logger.warning(
            "bible_generation request_id=%s assessment_id=%s outcome=rejected replay=false error_type=%s",
            payload.request_id, attempt.id, type(exc).__name__,
        )
        db.delete(attempt)
        db.commit()
        raise HTTPException(status_code=503, detail="Bible Learning content could not be generated safely. Please try again.") from None

    metadata = {**generated.metadata, "request_fingerprint": fingerprint}
    attempt.questions_json = json.dumps(generated.questions, ensure_ascii=False)
    attempt.question_schema_version = QUESTION_SCHEMA_VERSION
    attempt.curriculum_catalog_version = None
    attempt.generation_metadata_json = json.dumps(metadata)
    attempt.quality_status = "accepted"
    attempt.generated_at = datetime.now(timezone.utc)
    attempt.status = "ready"
    content = {
        "catalog_version": BIBLE_CATALOG_VERSION,
        "category_id": payload.category_id,
        "category": topic["category_name"],
        "topic_id": topic["id"],
        **generated.lesson,
        "scripture_text_policy": "references_and_paraphrases_only",
    }
    interaction = LearningInteraction(
        student_id=student.id, user_id=current_user.id, module_name="bible_learning",
        category=f"assessment:{attempt.id}", topic=topic["title"], title=generated.lesson["lesson_title"],
        content_json=json.dumps(content, ensure_ascii=False),
        assignment_json=json.dumps({"assessment_id": attempt.id}), status="generated",
    )
    db.add(interaction)
    record_assessment_created(db, attempt, current_user)
    finalize_ai_operation(
        db, reservation_id=reservation.id, operation_type="bible_lesson_generation",
        request_reference=payload.request_id, parent_id=current_user.parent_id or 0,
        student_id=student.id, metadata=metadata,
    )
    db.commit()
    db.refresh(attempt)
    token_usage = generated.metadata.get("token_usage", {})
    logger.info(
        "bible_generation request_id=%s assessment_id=%s outcome=accepted replay=false provider=%s model=%s input_tokens=%s output_tokens=%s",
        payload.request_id, attempt.id, generated.metadata.get("provider", "unknown"),
        generated.metadata.get("model", "unknown"), token_usage.get("input_tokens", "unavailable"),
        token_usage.get("output_tokens", "unavailable"),
    )
    return _lesson_payload(attempt, interaction)


@router.get("/learner/lessons", response_model=BibleLearningLibraryPage)
def list_bible_lessons(
    category_id: str | None = Query(default=None, min_length=2, max_length=80),
    topic_id: str | None = Query(default=None, min_length=2, max_length=100),
    status: Literal["ready", "submitted", "marking", "marking_failed", "needs_review", "marked", "released"] | None = None,
    cursor: str | None = Query(default=None, pattern=r"^[1-9][0-9]*$"),
    limit: int = Query(default=8, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    student_id = current_user.student_id or 0
    linked = LearningInteraction.category == literal("assessment:") + cast(AssessmentAttempt.id, String)
    query = select(LearningInteraction, AssessmentAttempt).join(AssessmentAttempt, linked).where(
        LearningInteraction.student_id == student_id,
        AssessmentAttempt.student_id == student_id,
        LearningInteraction.module_name == "bible_learning",
        AssessmentAttempt.status.in_(_VISIBLE_STATUSES),
    )
    if status:
        query = query.where(AssessmentAttempt.status == status)
    if cursor:
        query = query.where(LearningInteraction.id < int(cursor))
    # Filter the small learner-owned history before slicing so category/topic
    # filters and the cursor never skip matching rows. A future large catalog
    # can promote these indexed fields to additive columns.
    rows = db.execute(query.order_by(LearningInteraction.id.desc())).all()
    visible_rows = []
    for interaction, attempt in rows:
        content = json.loads(interaction.content_json or "{}")
        if category_id and content.get("category_id") != category_id:
            continue
        if topic_id and content.get("topic_id") != topic_id:
            continue
        visible_rows.append((interaction, attempt, content))
        if len(visible_rows) > limit:
            break
    items = []
    for interaction, attempt, content in visible_rows[:limit]:
        items.append({
            "assessment_id": attempt.id,
            "category_id": content["category_id"], "category": content["category"],
            "topic_id": content["topic_id"], "topic": attempt.topic,
            "lesson_title": content["lesson_title"], "scripture_references": content["scripture_references"],
            "created_at": interaction.created_at, "assessment_status": attempt.status,
            "allowed_actions": _actions(attempt),
            "lesson_path": f"/learner/bible/{attempt.id}", "quiz_path": f"/learner/practice/{attempt.id}",
        })
    next_cursor = str(visible_rows[limit - 1][0].id) if len(visible_rows) > limit else None
    return {"items": items, "next_cursor": next_cursor}


@router.get("/learner/lessons/{assessment_id}", response_model=BibleLearningLessonResponse)
def get_bible_lesson(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_learner),
):
    attempt = db.scalar(select(AssessmentAttempt).where(
        AssessmentAttempt.id == assessment_id,
        AssessmentAttempt.student_id == (current_user.student_id or 0),
    ))
    if attempt is None:
        raise HTTPException(status_code=404, detail="Bible lesson not found")
    interaction = _interaction(db, attempt.student_id, assessment_id)
    if interaction is None:
        raise HTTPException(status_code=404, detail="Bible lesson not found")
    return _lesson_payload(attempt, interaction)
