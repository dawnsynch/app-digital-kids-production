from __future__ import annotations

import json
import pytest
from fastapi import HTTPException

from backend.app.config import get_settings
from backend.app.services.practice_generation import (
    GenerationResult,
    QuestionGenerationError,
    generate_validated_questions,
)


def _questions(count: int = 5) -> dict:
    return {
        "questions": [
            {
                "id": index,
                "question": f"Explain Fractions concept {index} using example number {index}.",
                "expected_answer": f"A correct explanation and distinct example {index}.",
                "marking_guide": "One mark for the idea and one for the example.",
                "marks": 2,
                "skill_tested": f"Application {index}",
            }
            for index in range(1, count + 1)
        ]
    }


def _generate(provider, **settings):
    config = get_settings().model_copy(update={"generation_quality_retry_count": 0, **settings})
    return generate_validated_questions(
        grade=5,
        term=1,
        subject="Mathematics",
        strand="Fractions",
        difficulty="Medium",
        count=5,
        generator=provider,
        settings_override=config,
    )


def test_valid_generation_is_typed_and_records_non_sensitive_metadata():
    result = _generate(lambda **_kwargs: _questions())
    assert isinstance(result, GenerationResult)
    assert len(result.questions) == 5
    assert result.metadata["outcome"] == "accepted"
    assert result.metadata["question_schema_version"] == "phase4a1-text-v1"
    assert "prompt" not in json.dumps(result.metadata).lower()


@pytest.mark.parametrize(
    ("mutate", "category"),
    [
        (lambda body: body["questions"].__setitem__(1, dict(body["questions"][0], id=2)), "duplicate_questions"),
        (lambda body: body["questions"][0].update(question_type="multiple_choice"), "unsupported_question_format"),
        (lambda body: body["questions"][0].update(expected_answer=""), "invalid_question_structure"),
        (lambda body: body["questions"][0].update(id=8), "invalid_question_ids"),
        (lambda body: body["questions"][0].update(question=body["questions"][0]["expected_answer"]), "answer_key_leakage"),
        (lambda body: body["questions"][0].update(question="Compare fractions. Expected answer: one half is larger."), "answer_key_leakage"),
    ],
)
def test_malformed_or_unsafe_provider_outputs_are_rejected(mutate, category):
    body = _questions()
    mutate(body)
    with pytest.raises(QuestionGenerationError) as caught:
        _generate(lambda **_kwargs: body)
    assert caught.value.category == category


def test_response_size_is_bounded():
    with pytest.raises(QuestionGenerationError) as caught:
        _generate(lambda **_kwargs: _questions(), max_generation_response_bytes=100)
    assert caught.value.category == "response_too_large"


def test_quality_retry_is_bounded_but_provider_timeout_is_not_quality_retried():
    calls = 0

    def malformed_then_valid(**_kwargs):
        nonlocal calls
        calls += 1
        return {"questions": []} if calls == 1 else _questions()

    config = get_settings().model_copy(update={"generation_quality_retry_count": 1})
    result = generate_validated_questions(grade=5, term=1, subject="Mathematics", strand="Fractions", difficulty="Medium", count=5, generator=malformed_then_valid, settings_override=config)
    assert len(result.questions) == 5 and calls == 2

    timeout_calls = 0
    def timeout(**_kwargs):
        nonlocal timeout_calls
        timeout_calls += 1
        raise TimeoutError("provider timeout diagnostic")

    with pytest.raises(TimeoutError):
        generate_validated_questions(grade=5, term=1, subject="Mathematics", strand="Fractions", difficulty="Medium", count=5, generator=timeout, settings_override=config)
    assert timeout_calls == 1


def test_curriculum_mismatch_is_rejected_before_provider_call():
    calls = 0
    def provider(**_kwargs):
        nonlocal calls
        calls += 1
        return _questions()

    with pytest.raises(HTTPException) as caught:
        generate_validated_questions(grade=5, term=1, subject="Unknown", strand="Fractions", difficulty="Medium", count=5, generator=provider)
    assert caught.value.status_code == 400
    assert calls == 0


def test_simple_mathematics_contradiction_is_rejected():
    body = _questions()
    body["questions"][0].update(question="What is 2 + 2?", expected_answer="5")
    with pytest.raises(QuestionGenerationError) as caught:
        _generate(lambda **_kwargs: body)
    assert caught.value.category == "contradictory_answer"
