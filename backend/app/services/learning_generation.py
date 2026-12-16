from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..config import Settings, get_settings
from .cbc_curriculum import subject_record_by_id, verified_curriculum_context
from .openai_service import ProviderQuestionGeneration, generate_learning_package
from .practice_generation import (
    QuestionGenerationError,
    generation_metadata,
    validate_generated_questions,
)
from .safety_service import validate_child_safe_text

LEARNING_PROMPT_VERSION = "phase4a3-learning-v1"
INJECTION_PATTERN = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,30}\b(instruction|prompt|rule)|\b(system|developer)\s+(prompt|message)|jailbreak|<script",
    re.IGNORECASE,
)


class WorkedExample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=2, max_length=160)
    problem: str = Field(min_length=5, max_length=1000)
    steps: list[str] = Field(min_length=1, max_length=8)
    solution: str = Field(min_length=2, max_length=1200)


class LessonContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    lesson_title: str = Field(min_length=2, max_length=160)
    objectives: list[str] = Field(min_length=1, max_length=5)
    explanation: str = Field(min_length=20, max_length=6000)
    key_concepts: list[str] = Field(min_length=1, max_length=8)
    worked_examples: list[WorkedExample] = Field(min_length=1, max_length=4)


@dataclass(frozen=True)
class ValidatedLearningPackage:
    subject: dict[str, Any]
    topic: str
    lesson: dict[str, Any]
    questions: list[dict[str, Any]]
    curriculum_context: dict[str, Any] | None
    metadata: dict[str, Any]


def validate_topic(topic: str) -> str:
    normalized = " ".join(topic.split())
    if len(normalized) < 2 or len(normalized) > 120:
        raise HTTPException(status_code=400, detail="Topic must contain between 2 and 120 characters")
    if INJECTION_PATTERN.search(normalized):
        raise HTTPException(status_code=400, detail="Topic contains unsupported instructional text")
    try:
        validate_child_safe_text(normalized)
    except ValueError:
        raise HTTPException(status_code=400, detail="Topic is not suitable for this learning experience") from None
    return normalized


def _validated_lesson(payload: Any, settings: Settings) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise QuestionGenerationError("invalid_lesson_structure")
    lesson_payload = {key: payload.get(key) for key in LessonContent.model_fields}
    try:
        lesson = LessonContent.model_validate(lesson_payload)
    except ValidationError:
        raise QuestionGenerationError("invalid_lesson_structure") from None
    values = [lesson.lesson_title, lesson.explanation, *lesson.objectives, *lesson.key_concepts]
    for example in lesson.worked_examples:
        values.extend([example.title, example.problem, *example.steps, example.solution])
    try:
        for value in values:
            validate_child_safe_text(value.strip())
    except ValueError:
        raise QuestionGenerationError("unsafe_content") from None
    dumped = lesson.model_dump()
    if len(json.dumps(dumped, ensure_ascii=False).encode()) > settings.max_generation_response_bytes:
        raise QuestionGenerationError("response_too_large")
    return dumped


def generate_validated_learning_package(
    *, generation_mode: Literal["general", "cbc_aligned"], grade: int, subject_id: str, topic: str,
    difficulty: str, count: int, learning_objective: str | None = None, strand_id: str | None = None,
    sub_strand_id: str | None = None, objective_id: str | None = None, language: str = "English",
    generator: Callable[..., Any] | None = None, settings_override: Settings | None = None,
) -> ValidatedLearningPackage:
    settings = settings_override or get_settings()
    subject = subject_record_by_id(grade, subject_id)
    if subject_id == "christian-religious-education":
        raise HTTPException(status_code=400, detail="This subject is not available in General AI Learning")
    normalized_topic = validate_topic(topic)
    if difficulty not in {"Easy", "Medium", "Hard"}:
        raise HTTPException(status_code=400, detail="Difficulty is not supported")
    if count not in {5, 10} or count > settings.max_questions_per_request:
        raise HTTPException(status_code=400, detail="Question count must be 5 or 10")
    if learning_objective:
        learning_objective = " ".join(learning_objective.split())
        if len(learning_objective) > 240 or INJECTION_PATTERN.search(learning_objective):
            raise HTTPException(status_code=400, detail="Learning objective contains unsupported instructional text")
        try:
            validate_child_safe_text(learning_objective)
        except ValueError:
            raise HTTPException(status_code=400, detail="Learning objective is not suitable") from None
    curriculum_context = None
    if generation_mode == "cbc_aligned":
        if not strand_id or not sub_strand_id:
            raise HTTPException(status_code=400, detail="CBC-aligned learning requires a verified strand and sub-strand")
        curriculum_context = verified_curriculum_context(
            grade=grade, subject_id=subject_id, strand_id=strand_id, sub_strand_id=sub_strand_id,
            objective_id=objective_id,
        )
        normalized_topic = curriculum_context["sub_strand"]
        if curriculum_context.get("learning_outcome"):
            learning_objective = curriculum_context["learning_outcome"]

    provider = generator or generate_learning_package
    last_error: QuestionGenerationError | None = None
    for attempt in range(1, settings.generation_quality_retry_count + 2):
        raw = provider(
            generation_mode=generation_mode, grade=grade, subject=subject["name"], topic=normalized_topic,
            difficulty=difficulty, count=count, learning_objective=learning_objective, language=language,
            curriculum_context=curriculum_context,
        )
        payload, provider_metadata = (raw.payload, raw.metadata) if isinstance(raw, ProviderQuestionGeneration) else (raw, {})
        try:
            lesson = _validated_lesson(payload, settings)
            questions = validate_generated_questions(payload, count=count, subject=subject["name"], settings=settings)
            metadata = generation_metadata(provider_metadata, attempt, settings, LEARNING_PROMPT_VERSION)
            metadata["generation_mode"] = generation_mode
            metadata["curriculum_alignment"] = "source_verified" if curriculum_context else "not_requested"
            return ValidatedLearningPackage(subject, normalized_topic, lesson, questions, curriculum_context, metadata)
        except QuestionGenerationError as exc:
            last_error = exc
    assert last_error is not None
    raise last_error
