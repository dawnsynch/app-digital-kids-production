from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..config import Settings, get_settings
from .bible_catalog import BIBLE_CATALOG_VERSION
from .openai_service import ProviderQuestionGeneration, generate_bible_learning_package
from .practice_generation import (
    QuestionGenerationError,
    generation_metadata,
    validate_generated_questions,
)
from .safety_service import validate_child_safe_text

BIBLE_PROMPT_VERSION = "phase4c1-bible-v1"
_QUOTATION_MARKS = re.compile(r'["“”]')
_REFERENCE_PATTERN = re.compile(r"\b(?:[1-3]\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+\d{1,3}:\d{1,3}(?:-\d{1,3})?\b")
_NUMBERED_QUESTION_LABEL = re.compile(r"\bquestion\s+\d+\b", re.IGNORECASE)


class BibleLessonContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    lesson_title: str = Field(min_length=2, max_length=160)
    objectives: list[str] = Field(min_length=1, max_length=5)
    scripture_references: list[str] = Field(min_length=1, max_length=4)
    scripture_summary: str = Field(min_length=20, max_length=2000)
    story_or_explanation: str = Field(min_length=20, max_length=6000)
    spiritual_lessons: list[str] = Field(min_length=1, max_length=6)
    practical_examples: list[str] = Field(min_length=1, max_length=6)
    reflection_questions: list[str] = Field(min_length=1, max_length=5)


@dataclass(frozen=True)
class ValidatedBiblePackage:
    lesson: dict[str, Any]
    questions: list[dict[str, Any]]
    metadata: dict[str, Any]


def _reject_numbered_question_duplicates(questions: list[dict[str, Any]]) -> None:
    """Reject prompts made unique only by labels such as 'question 1'."""
    semantic_prompts = [
        " ".join(_NUMBERED_QUESTION_LABEL.sub("question", item["question"]).casefold().split())
        for item in questions
    ]
    if len(set(semantic_prompts)) != len(semantic_prompts):
        raise QuestionGenerationError("duplicate_questions")


def _validate_lesson(payload: Any, topic: dict[str, Any], settings: Settings) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise QuestionGenerationError("invalid_bible_lesson_structure")
    try:
        lesson = BibleLessonContent.model_validate({key: payload.get(key) for key in BibleLessonContent.model_fields})
    except ValidationError:
        raise QuestionGenerationError("invalid_bible_lesson_structure") from None

    allowed_references = set(topic["scripture_references"])
    if set(lesson.scripture_references) != allowed_references:
        raise QuestionGenerationError("unapproved_scripture_reference")
    prose = [
        lesson.lesson_title,
        lesson.scripture_summary,
        lesson.story_or_explanation,
        *lesson.objectives,
        *lesson.spiritual_lessons,
        *lesson.practical_examples,
        *lesson.reflection_questions,
    ]
    for value in prose:
        try:
            validate_child_safe_text(value.strip())
        except ValueError:
            raise QuestionGenerationError("unsafe_content") from None
    # Phase 4C-1 intentionally stores no verse quotations. Scripture content is
    # a labelled paraphrase and every embedded reference must be in the catalog.
    if any(_QUOTATION_MARKS.search(value) for value in prose):
        raise QuestionGenerationError("attributed_quotation_not_allowed")
    discovered = set(_REFERENCE_PATTERN.findall(" ".join(prose)))
    if not discovered.issubset(allowed_references):
        raise QuestionGenerationError("unapproved_scripture_reference")
    dumped = lesson.model_dump()
    if len(json.dumps(dumped, ensure_ascii=False).encode()) > settings.max_generation_response_bytes:
        raise QuestionGenerationError("response_too_large")
    return dumped


def generate_validated_bible_package(
    *, grade: int, topic: dict[str, Any], difficulty: str, count: int,
    generator: Callable[..., Any] | None = None, settings_override: Settings | None = None,
) -> ValidatedBiblePackage:
    settings = settings_override or get_settings()
    if grade not in {5, 6, 7}:
        raise QuestionGenerationError("unsupported_grade")
    if difficulty not in {"Easy", "Medium", "Hard"}:
        raise QuestionGenerationError("unsupported_difficulty")
    if count != 5 or count > settings.max_questions_per_request:
        raise QuestionGenerationError("invalid_question_count")
    provider = generator or generate_bible_learning_package
    last_error: QuestionGenerationError | None = None
    for attempt in range(1, settings.generation_quality_retry_count + 2):
        raw = provider(grade=grade, topic=topic, difficulty=difficulty, count=count)
        payload, provider_metadata = (raw.payload, raw.metadata) if isinstance(raw, ProviderQuestionGeneration) else (raw, {})
        try:
            lesson = _validate_lesson(payload, topic, settings)
            questions = validate_generated_questions(payload, count=count, subject="Bible Learning", settings=settings)
            _reject_numbered_question_duplicates(questions)
            if any(
                _QUOTATION_MARKS.search(str(question[field]))
                for question in questions
                for field in ("question", "expected_answer", "marking_guide", "skill_tested")
            ):
                raise QuestionGenerationError("attributed_quotation_not_allowed")
            metadata = generation_metadata(provider_metadata, attempt, settings, BIBLE_PROMPT_VERSION)
            metadata.update({
                "domain": "bible_learning",
                "bible_catalog_version": BIBLE_CATALOG_VERSION,
                "scripture_text_policy": "references_and_paraphrases_only",
                "topic_id": topic["id"],
            })
            return ValidatedBiblePackage(lesson=lesson, questions=questions, metadata=metadata)
        except QuestionGenerationError as exc:
            last_error = exc
    assert last_error is not None
    raise last_error
