import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.database import SessionLocal
from backend.app.models import AssessmentAttempt, LearningInteraction
from backend.app.services.bible_catalog import bible_topic
from backend.app.services.bible_generation import generate_validated_bible_package
from backend.app.services.fallback_service import mock_bible_learning_package
from backend.app.services.practice_generation import QuestionGenerationError


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _learner(client: TestClient, name: str = "Bible Learner") -> tuple[dict, dict, dict]:
    parent = client.post(
        "/auth/register-parent",
        json={"full_name": "Bible Parent", "email": f"{uuid4().hex}@example.com", "password": "password123"},
    ).json()
    student = client.post(
        "/students", json={"name": name, "grade": 5}, headers=_headers(parent["access_token"]),
    ).json()
    client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "246810"}, headers=_headers(parent["access_token"]),
    )
    handoff = client.post(
        f"/students/{student['id']}/learner-handoff", headers=_headers(parent["access_token"]),
    ).json()
    learner = client.post("/auth/learner/redeem", json={"challenge": handoff["challenge"], "pin": "246810"}).json()
    return parent, student, learner


def _payload(request_id: str = "bible_request_123456") -> dict:
    return {
        "request_id": request_id,
        "category_id": "life-and-teachings-of-jesus",
        "topic_id": "the-good-samaritan",
        "difficulty": "Medium",
        "question_count": 5,
    }


def test_options_are_curated_grade_aware_and_parent_denied(client: TestClient):
    parent, _, learner = _learner(client)
    response = client.get("/bible-learning/learner/options", headers=_headers(learner["access_token"]))
    assert response.status_code == 200
    body = response.json()
    assert body["catalog_version"] == "phase4c1-curated-v1"
    assert body["scripture_text_policy"] == "references_and_paraphrases_only"
    assert {item["id"] for item in body["categories"]} == {
        "bible-stories", "life-and-teachings-of-jesus", "christian-values",
        "prayer-and-spiritual-growth", "character-development", "bible-knowledge",
    }
    assert all(
        topic["verification_status"] == "technical_review_complete_human_review_pending"
        for category in body["categories"] for topic in category["topics"]
    )
    assert client.get("/bible-learning/learner/options", headers=_headers(parent["access_token"])).status_code == 403


def test_lesson_is_idempotent_persistent_retrievable_and_answer_safe(client: TestClient):
    _, student, learner = _learner(client)
    headers = _headers(learner["access_token"])
    first = client.post("/bible-learning/learner/lessons", json=_payload(), headers=headers)
    replay = client.post("/bible-learning/learner/lessons", json=_payload(), headers=headers)
    assert first.status_code == replay.status_code == 200
    assert first.json() == replay.json()
    body = first.json()
    assert body["topic"] == "The Good Samaritan"
    assert body["scripture_references"] == ["Luke 10:25-37"]
    assert body["scripture_text_policy"] == "references_and_paraphrases_only"
    assert body["quiz_path"] == f"/learner/practice/{body['assessment_id']}"
    assert "expected_answer" not in json.dumps(body).lower()
    assert "marking_guide" not in json.dumps(body).lower()

    retrieved = client.get(f"/bible-learning/learner/lessons/{body['assessment_id']}", headers=headers)
    assert retrieved.status_code == 200
    assert retrieved.json() == body
    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, body["assessment_id"])
        assert attempt is not None and attempt.student_id == student["id"]
        assert attempt.subject == "Bible Learning" and attempt.curriculum_catalog_version is None
        assert "expected_answer" in attempt.questions_json
        metadata = json.loads(attempt.generation_metadata_json or "{}")
        assert metadata["domain"] == "bible_learning"
        assert metadata["bible_catalog_version"] == "phase4c1-curated-v1"
        interaction = db.scalar(select(LearningInteraction).where(
            LearningInteraction.module_name == "bible_learning",
            LearningInteraction.category == f"assessment:{attempt.id}",
        ))
        assert interaction is not None
        assert "expected_answer" not in (interaction.content_json or "")

    conflict = client.post(
        "/bible-learning/learner/lessons",
        json={**_payload(), "topic_id": "jesus-calms-the-storm"}, headers=headers,
    )
    assert conflict.status_code == 409


def test_new_request_ids_create_distinct_topic_assessments_with_topic_specific_questions(client: TestClient):
    _, _, learner = _learner(client)
    headers = _headers(learner["access_token"])
    david = client.post(
        "/bible-learning/learner/lessons",
        json={
            **_payload("bible_david_distinct_123456"),
            "category_id": "bible-stories",
            "topic_id": "david-and-goliath",
        },
        headers=headers,
    )
    samaritan = client.post(
        "/bible-learning/learner/lessons",
        json=_payload("bible_samaritan_distinct_123456"),
        headers=headers,
    )
    assert david.status_code == samaritan.status_code == 200
    assert david.json()["assessment_id"] != samaritan.json()["assessment_id"]
    assert david.json()["topic"] == "David and Goliath"
    assert samaritan.json()["topic"] == "The Good Samaritan"
    assert all("David and Goliath" in item["question"] for item in david.json()["questions"])
    assert all("The Good Samaritan" in item["question"] for item in samaritan.json()["questions"])
    assert len({item["question"] for item in david.json()["questions"]}) == 5
    assert len({item["skill_tested"] for item in david.json()["questions"]}) == 5
    assert david.json()["quiz_path"].endswith(str(david.json()["assessment_id"]))
    assert samaritan.json()["quiz_path"].endswith(str(samaritan.json()["assessment_id"]))


@pytest.mark.parametrize("overrides", [
    {"category_id": "not-a-category"},
    {"topic_id": "not-a-topic"},
    {"category_id": "bible-stories", "topic_id": "the-good-samaritan"},
    {"question_count": 10},
])
def test_unsupported_category_topic_pair_and_count_are_rejected_without_persistence(
    client: TestClient, overrides: dict,
):
    _, _, learner = _learner(client)
    response = client.post(
        "/bible-learning/learner/lessons",
        json={**_payload(f"invalid_{uuid4().hex}"), **overrides}, headers=_headers(learner["access_token"]),
    )
    assert response.status_code in {400, 422}
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 0


def test_validator_rejects_unapproved_reference_malformed_content_and_duplicate_questions():
    topic = bible_topic("life-and-teachings-of-jesus", "the-good-samaritan", 5)

    def bad_reference(**kwargs):
        payload = mock_bible_learning_package(kwargs["grade"], kwargs["topic"], kwargs["difficulty"], kwargs["count"])
        payload["scripture_references"] = ["Imaginary 99:1-2"]
        return payload

    with pytest.raises(QuestionGenerationError) as reference_error:
        generate_validated_bible_package(grade=5, topic=topic, difficulty="Medium", count=5, generator=bad_reference)
    assert reference_error.value.category == "unapproved_scripture_reference"

    def malformed(**_kwargs):
        return {"lesson_title": "Incomplete", "questions": []}

    with pytest.raises(QuestionGenerationError) as structure_error:
        generate_validated_bible_package(grade=5, topic=topic, difficulty="Medium", count=5, generator=malformed)
    assert structure_error.value.category == "invalid_bible_lesson_structure"

    def duplicates(**kwargs):
        payload = mock_bible_learning_package(kwargs["grade"], kwargs["topic"], kwargs["difficulty"], kwargs["count"])
        payload["questions"] = [{**payload["questions"][0], "id": index} for index in range(1, 6)]
        return payload

    with pytest.raises(QuestionGenerationError) as duplicate_error:
        generate_validated_bible_package(grade=5, topic=topic, difficulty="Medium", count=5, generator=duplicates)
    assert duplicate_error.value.category == "duplicate_questions"

    def numbered_duplicates(**kwargs):
        payload = mock_bible_learning_package(kwargs["grade"], kwargs["topic"], kwargs["difficulty"], kwargs["count"])
        payload["questions"] = [
            {
                **payload["questions"][0],
                "id": index,
                "question": f"The Good Samaritan question {index}: What important idea can a learner explain?",
            }
            for index in range(1, 6)
        ]
        return payload

    with pytest.raises(QuestionGenerationError) as numbered_duplicate_error:
        generate_validated_bible_package(
            grade=5, topic=topic, difficulty="Medium", count=5, generator=numbered_duplicates,
        )
    assert numbered_duplicate_error.value.category == "duplicate_questions"

    def attributed_quote(**kwargs):
        payload = mock_bible_learning_package(kwargs["grade"], kwargs["topic"], kwargs["difficulty"], kwargs["count"])
        payload["story_or_explanation"] = 'The lesson says “an invented quotation” and attributes it to Scripture.'
        return payload

    with pytest.raises(QuestionGenerationError) as quotation_error:
        generate_validated_bible_package(
            grade=5, topic=topic, difficulty="Medium", count=5, generator=attributed_quote,
        )
    assert quotation_error.value.category == "attributed_quotation_not_allowed"


def test_provider_failure_is_safe_and_does_not_leave_partial_data(client: TestClient, monkeypatch):
    _, _, learner = _learner(client)
    monkeypatch.setattr(
        "backend.app.routes.bible_learning.generate_validated_bible_package",
        lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("private provider diagnostic")),
    )
    response = client.post(
        "/bible-learning/learner/lessons", json=_payload("bible_failure_123456"),
        headers=_headers(learner["access_token"]),
    )
    assert response.status_code == 503
    assert "private provider diagnostic" not in response.text
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 0
        assert db.scalar(select(func.count(LearningInteraction.id))) == 0


def test_quota_is_reused_and_no_attempt_is_created(client: TestClient, monkeypatch):
    _, _, learner = _learner(client)
    monkeypatch.setattr("backend.app.routes.bible_learning.settings.max_ai_requests_per_learner_per_hour", 0)
    response = client.post(
        "/bible-learning/learner/lessons", json=_payload("bible_quota_123456"),
        headers=_headers(learner["access_token"]),
    )
    assert response.status_code == 429
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 0


def test_library_and_detail_are_isolated_between_learners(client: TestClient):
    parent, _, learner = _learner(client)
    headers = _headers(learner["access_token"])
    lesson = client.post(
        "/bible-learning/learner/lessons", json=_payload("bible_library_123456"), headers=headers,
    ).json()
    library = client.get("/bible-learning/learner/lessons", headers=headers)
    assert library.status_code == 200
    assert library.json()["items"][0]["assessment_id"] == lesson["assessment_id"]
    assert "expected_answer" not in json.dumps(library.json()).lower()
    assert client.get("/bible-learning/learner/lessons", headers=_headers(parent["access_token"])).status_code == 403

    _, _, other = _learner(client, "Other Learner")
    other_headers = _headers(other["access_token"])
    assert client.get("/bible-learning/learner/lessons", headers=other_headers).json()["items"] == []
    assert client.get(
        f"/bible-learning/learner/lessons/{lesson['assessment_id']}", headers=other_headers,
    ).status_code == 404


def test_existing_assessment_submission_endpoint_accepts_bible_quiz(client: TestClient):
    _, _, learner = _learner(client)
    headers = _headers(learner["access_token"])
    lesson = client.post(
        "/bible-learning/learner/lessons", json=_payload("bible_submit_123456"), headers=headers,
    ).json()
    assessment_id = lesson["assessment_id"]
    quiz = client.get(f"/revision/learner/{assessment_id}", headers=headers)
    assert quiz.status_code == 200
    answers = [{"question_id": item["id"], "answer": "A clear answer based on the lesson."} for item in quiz.json()["questions"]]
    submitted = client.post(
        f"/revision/learner/{assessment_id}/submit",
        json={"request_id": "bible_submission_123456", "answers": answers}, headers=headers,
    )
    assert submitted.status_code == 200
