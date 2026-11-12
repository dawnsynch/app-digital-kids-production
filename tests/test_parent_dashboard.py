import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.database import SessionLocal
from backend.app.models import AssessmentAttempt
from backend.app.security import _encode_jwt, get_settings


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _parent(client: TestClient, label: str) -> dict:
    response = client.post(
        "/auth/register-parent",
        json={"full_name": f"{label} Parent", "email": f"{uuid4().hex}@example.com", "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()


def _student(client: TestClient, parent: dict, name: str, grade: int = 5) -> dict:
    response = client.post("/students", json={"name": name, "grade": grade}, headers=_headers(parent["access_token"]))
    assert response.status_code == 200
    return response.json()


def _learner_token(client: TestClient, parent: dict, student: dict) -> str:
    headers = _headers(parent["access_token"])
    assert client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "246810"}, headers=headers,
    ).status_code == 200
    challenge = client.post(f"/students/{student['id']}/learner-handoff", headers=headers).json()["challenge"]
    return client.post("/auth/learner/redeem", json={"challenge": challenge, "pin": "246810"}).json()["access_token"]


def _attempt(student_id: int, status: str, sequence: int, score: float = 8, total: float = 10) -> AssessmentAttempt:
    submitted = datetime(2026, 2, 1, 8, tzinfo=timezone.utc) + timedelta(hours=sequence)
    result = None
    marking_completed = None
    released = None
    if status in {"needs_review", "marked", "released"}:
        marking_completed = submitted + timedelta(minutes=10)
        result = json.dumps({
            "score": score, "total_marks": total, "percentage": score / total * 100,
            "overall_feedback": "Feedback", "weak_areas": [], "strengths": [], "recommendations": [],
            "marked_questions": [{
                "question_id": 1, "question": "Question", "student_answer": "Answer",
                "expected_answer": "Expected", "marks_awarded": score, "total_marks": total, "feedback": "Feedback",
            }],
        })
    if status == "released":
        released = submitted + timedelta(minutes=20)
    return AssessmentAttempt(
        student_id=student_id, grade=5, term=1, subject="Mathematics", topic="Fractions",
        difficulty="Medium", question_count=1, questions_json="[]", student_answers_json="[]",
        result_json=result, score=score if result else None, total_marks=total if result else None,
        status=status, submission_version=1, marking_version=1 if result else 0,
        submitted_at=submitted, marking_completed_at=marking_completed, released_at=released,
        created_at=submitted - timedelta(minutes=5),
    )


def test_dashboard_empty_parent_and_parent_identity(client: TestClient):
    parent = _parent(client, "Empty")
    response = client.get("/parent/dashboard", headers=_headers(parent["access_token"]))
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert payload["parent"]["full_name"] == "Empty Parent"
    assert payload["learners"] == []
    assert payload["selected_learner"] is None
    assert payload["progress"] is None
    assert payload["review_queue"] == {"items": [], "next_cursor": None}


def test_dashboard_scopes_progress_and_review_counts_to_one_owned_learner(client: TestClient):
    parent = _parent(client, "Owner")
    first = _student(client, parent, "First Learner")
    second = _student(client, parent, "Second Learner", 6)
    with SessionLocal() as db:
        db.add_all([
            _attempt(first["id"], "submitted", 1), _attempt(first["id"], "marking_failed", 2),
            _attempt(first["id"], "needs_review", 3), _attempt(first["id"], "marked", 4),
            _attempt(first["id"], "released", 5, 7, 10),
            _attempt(second["id"], "released", 6, 1, 10), _attempt(second["id"], "submitted", 7),
        ])
        db.commit()
    response = client.get(f"/parent/dashboard?student_id={first['id']}", headers=_headers(parent["access_token"]))
    assert response.status_code == 200
    payload = response.json()
    assert [learner["name"] for learner in payload["learners"]] == ["Second Learner", "First Learner"]
    assert payload["selected_learner"]["id"] == first["id"]
    assert payload["progress"]["completed_assessments"] == 1
    assert payload["progress"]["average_percentage"] == 70
    assert len(payload["recent_released"]) == 1
    assert payload["review_counts"] == {"submitted": 1, "marking": 0, "marking_failed": 1, "needs_review": 1, "marked": 1}
    assert {item["student_id"] for item in payload["review_queue"]["items"]} == {first["id"]}
    assert all(item["status"] != "released" for item in payload["review_queue"]["items"])


def test_dashboard_review_queue_pagination_is_stable_and_ordered(client: TestClient):
    parent = _parent(client, "Paging")
    student = _student(client, parent, "Paging Learner")
    with SessionLocal() as db:
        db.add_all([_attempt(student["id"], "submitted", index) for index in range(1, 7)])
        db.commit()
    headers = _headers(parent["access_token"])
    first = client.get(f"/parent/dashboard?student_id={student['id']}&review_limit=2", headers=headers).json()
    second = client.get(
        f"/parent/dashboard?student_id={student['id']}&review_limit=2&review_cursor={first['review_queue']['next_cursor']}",
        headers=headers,
    ).json()
    first_ids = [item["assessment_id"] for item in first["review_queue"]["items"]]
    second_ids = [item["assessment_id"] for item in second["review_queue"]["items"]]
    assert first_ids == sorted(first_ids, reverse=True)
    assert second_ids == sorted(second_ids, reverse=True)
    assert not set(first_ids) & set(second_ids)
    assert first["review_queue"]["next_cursor"] is not None
    assert client.get(f"/parent/dashboard?student_id={student['id']}&review_cursor=bad", headers=headers).status_code == 422


def test_dashboard_conceals_cross_parent_and_rejects_learner_role(client: TestClient):
    owner = _parent(client, "Private")
    private_student = _student(client, owner, "Private Learner")
    intruder = _parent(client, "Intruder")
    intruder_student = _student(client, intruder, "Intruder Learner")
    learner_token = _learner_token(client, intruder, intruder_student)
    assert client.get(
        f"/parent/dashboard?student_id={private_student['id']}", headers=_headers(intruder["access_token"]),
    ).status_code == 404
    assert client.get("/parent/dashboard", headers=_headers(learner_token)).status_code == 403


def test_dashboard_rejects_missing_and_expired_sessions(client: TestClient):
    assert client.get("/parent/dashboard").status_code == 401
    settings = get_settings()
    expired = _encode_jwt({
        "sub": "999", "role": "parent", "aud": "digital-kids-api", "token_type": "account_access", "exp": 1,
    }, settings.jwt_secret_key, settings.jwt_algorithm)
    assert client.get("/parent/dashboard", headers=_headers(expired)).status_code == 401
