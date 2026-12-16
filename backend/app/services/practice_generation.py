from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..models import AssessmentAttempt, Student
from .cbc_curriculum import CATALOG_VERSION, validate_cbc_configuration
from .openai_service import ProviderQuestionGeneration, generate_revision_questions
from .admin_controls import effective_controls
from .safety_service import validate_child_safe_text

QUESTION_SCHEMA_VERSION = "phase4a1-text-v1"
CURRICULUM_CATALOG_VERSION = CATALOG_VERSION
PROMPT_VERSION = "phase4a1-revision-v1"


class QuestionGenerationError(ValueError):
    def __init__(self, category: str, message: str = "Generated questions failed validation") -> None:
        super().__init__(message)
        self.category = category


class GeneratedQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: int = Field(ge=1)
    question: str = Field(min_length=1)
    expected_answer: str = Field(min_length=1)
    marking_guide: str = Field(min_length=1)
    marks: int = Field(ge=1, le=5)
    skill_tested: str = Field(min_length=1)


@dataclass(frozen=True)
class GenerationResult:
    questions: list[dict[str, Any]]
    metadata: dict[str, Any] = field(default_factory=dict)


def _normalized(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _duplicates(questions: list[GeneratedQuestion]) -> bool:
    values = [_normalized(item.question) for item in questions]
    if len(set(values)) != len(values):
        return True
    token_sets = [set(value.split()) for value in values]
    for index, left in enumerate(token_sets):
        for right in token_sets[index + 1 :]:
            union = left | right
            # Conservative near-duplicate guard: avoid rejecting a legitimate
            # question set that shares curriculum wording and differs by task.
            if len(union) >= 6 and len(left & right) / len(union) >= 0.98:
                return True
    return False


def _validate_simple_math(question: GeneratedQuestion, subject: str) -> None:
    if subject != "Mathematics":
        return
    match = re.fullmatch(r"what is\s+(-?\d+)\s*([+\-*])\s*(-?\d+)\??", question.question.strip(), re.I)
    if not match:
        return
    left, operator, right = int(match.group(1)), match.group(2), int(match.group(3))
    expected = left + right if operator == "+" else left - right if operator == "-" else left * right
    answer_numbers = re.findall(r"-?\d+", question.expected_answer)
    if not answer_numbers or int(answer_numbers[0]) != expected:
        raise QuestionGenerationError("contradictory_answer")


def generation_metadata(
    provider_metadata: dict[str, Any], attempts: int, settings: Settings, generator_version: str = PROMPT_VERSION,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "generator_version": generator_version,
        "question_schema_version": QUESTION_SCHEMA_VERSION,
        "curriculum_catalog_version": CURRICULUM_CATALOG_VERSION,
        "provider": provider_metadata.get("provider", "unknown"),
        "model": provider_metadata.get("model", "unknown"),
        "outcome": "accepted",
        "generation_attempts": attempts,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    usage = provider_metadata.get("usage")
    if isinstance(usage, dict):
        input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
        if isinstance(input_tokens, int) and isinstance(output_tokens, int):
            result["token_usage"] = {"input_tokens": input_tokens, "output_tokens": output_tokens}
            cached_tokens = usage.get("cached_input_tokens")
            if isinstance(cached_tokens, int):
                result["token_usage"]["cached_input_tokens"] = cached_tokens
            if provider_metadata.get("provider_request_id"):
                result["provider_request_id"] = str(provider_metadata["provider_request_id"])
            if settings.openai_input_cost_per_million_usd is not None and settings.openai_output_cost_per_million_usd is not None:
                cost = (Decimal(input_tokens) * settings.openai_input_cost_per_million_usd + Decimal(output_tokens) * settings.openai_output_cost_per_million_usd) / Decimal(1_000_000)
                result["estimated_cost_usd"] = str(cost.quantize(Decimal("0.000001")))
    return result


def _validate_payload(payload: Any, *, count: int, subject: str, settings: Settings) -> list[dict[str, Any]]:
    raw_questions = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(raw_questions, list) or len(raw_questions) != count:
        raise QuestionGenerationError("invalid_question_count")
    try:
        questions = [GeneratedQuestion.model_validate(item) for item in raw_questions]
    except ValidationError as exc:
        category = "unsupported_question_format" if exc.errors()[0].get("type") == "extra_forbidden" else "invalid_question_structure"
        raise QuestionGenerationError(category) from None
    if [item.id for item in questions] != list(range(1, count + 1)):
        raise QuestionGenerationError("invalid_question_ids")
    limits = {"question": settings.max_generated_question_length, "expected_answer": settings.max_generated_answer_key_length, "marking_guide": settings.max_generated_marking_guide_length, "skill_tested": settings.max_generated_skill_length}
    for item in questions:
        for name, limit in limits.items():
            value = getattr(item, name).strip()
            if not value or len(value) > limit:
                raise QuestionGenerationError("invalid_field_length")
            try:
                validate_child_safe_text(value)
            except ValueError:
                raise QuestionGenerationError("unsafe_content") from None
        normalized_question = _normalized(item.question)
        normalized_answer = _normalized(item.expected_answer)
        answer_tokens = normalized_answer.split()
        if (
            normalized_question == normalized_answer
            or (len(answer_tokens) >= 3 and normalized_answer in normalized_question)
            or re.search(r"\b(expected answer|answer key|marking guide)\s*[:=]", item.question, re.I)
        ):
            raise QuestionGenerationError("answer_key_leakage")
        _validate_simple_math(item, subject)
    if _duplicates(questions):
        raise QuestionGenerationError("duplicate_questions")
    validated = [item.model_dump() for item in questions]
    if len(json.dumps({"questions": validated}, ensure_ascii=False).encode()) > settings.max_generation_response_bytes:
        raise QuestionGenerationError("response_too_large")
    return validated


def validate_generated_questions(payload: Any, *, count: int, subject: str, settings: Settings) -> list[dict[str, Any]]:
    return _validate_payload(payload, count=count, subject=subject, settings=settings)


def generate_validated_questions(*, grade: int, term: int, subject: str, strand: str, difficulty: str, count: int, generator: Callable[..., Any] | None = None, settings_override: Settings | None = None, allowed_question_counts: list[int] | None = None) -> GenerationResult:
    config = settings_override or get_settings()
    validate_cbc_configuration(grade=grade, term=term, subject=subject, strand=strand, difficulty=difficulty, question_count=count, max_questions=config.max_questions_per_request, allowed_question_counts=allowed_question_counts)
    provider = generator or generate_revision_questions
    last_error: QuestionGenerationError | None = None
    for attempt in range(1, config.generation_quality_retry_count + 2):
        raw = provider(grade=grade, term=term, subject=subject, topic=strand, difficulty=difficulty, count=count)
        payload, provider_metadata = (raw.payload, raw.metadata) if isinstance(raw, ProviderQuestionGeneration) else (raw, {})
        try:
            return GenerationResult(
                _validate_payload(payload, count=count, subject=subject, settings=config),
                generation_metadata(provider_metadata, attempt, config),
            )
        except QuestionGenerationError as exc:
            last_error = exc
    assert last_error is not None
    raise last_error


def generation_parts(result: GenerationResult | list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if isinstance(result, GenerationResult):
        return result.questions, result.metadata
    return result, {"generator_version": "external", "outcome": "accepted"}


def enforce_generation_quota(db: Session, student_id: int, config: Settings | None = None, *, question_count: int | None = None) -> None:
    settings = config or get_settings()
    controls = effective_controls(db, settings)
    now = datetime.now(timezone.utc)
    hour_count = db.scalar(select(func.count(AssessmentAttempt.id)).where(AssessmentAttempt.student_id == student_id, AssessmentAttempt.created_at >= now - timedelta(hours=1))) or 0
    day_count = db.scalar(select(func.count(AssessmentAttempt.id)).where(AssessmentAttempt.student_id == student_id, AssessmentAttempt.created_at >= now - timedelta(days=1))) or 0
    household_id = db.scalar(select(Student.parent_id).where(Student.id == student_id))
    household_count = 0
    if household_id is not None:
        household_count = db.scalar(
            select(func.count(AssessmentAttempt.id))
            .join(Student, Student.id == AssessmentAttempt.student_id)
            .where(Student.parent_id == household_id, AssessmentAttempt.created_at >= now - timedelta(days=1))
        ) or 0
    if question_count is not None and question_count > controls.max_questions_per_request:
        raise QuestionGenerationError("quota_exceeded", "Question count exceeds the current operational limit")
    if (
        hour_count >= settings.max_ai_requests_per_learner_per_hour
        or day_count >= controls.max_ai_requests_per_learner_per_day
        or household_count >= controls.max_ai_requests_per_household_per_day
    ):
        raise QuestionGenerationError("quota_exceeded", "Practice generation limit reached")
