import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.database import SessionLocal
from backend.app.models import AssessmentAttempt


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _family(client: TestClient, label: str) -> tuple[dict, dict, dict]:
    parent = client.post(
        "/auth/register-parent",
        json={"full_name": f"{label} Parent", "email": f"{uuid4().hex}@example.com", "password": "password123"},
    ).json()
    student = client.post(
        "/students", json={"name": f"{label} Learner", "grade": 5}, headers=_headers(parent["access_token"]),
    ).json()
    assert client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "246810"}, headers=_headers(parent["access_token"]),
    ).status_code == 200
    handoff = client.post(f"/students/{student['id']}/learner-handoff", headers=_headers(parent["access_token"])).json()
    learner = client.post("/auth/learner/redeem", json={"challenge": handoff["challenge"], "pin": "246810"}).json()
    return parent, student, learner


def _attempt(student_id: int, score: float | None, total: float | None, *, status: str = "released", days: int = 0, subject: str = "Mathematics", topic: str = "Fractions", valid_result: bool = True) -> AssessmentAttempt:
    when = datetime(2026, 1, 10, 9, tzinfo=timezone.utc) + timedelta(days=days)
    result = None
    if score is not None and total is not None:
        payload = {
            "score": score, "total_marks": total,
            "percentage": round(score / total * 100, 2) if total else 0,
            "overall_feedback": "Released feedback", "weak_areas": [], "strengths": [], "recommendations": [],
            "marked_questions": [{
                "question_id": 1, "question": "Question", "student_answer": "Answer",
                "expected_answer": "Expected", "marks_awarded": score, "total_marks": total, "feedback": "Feedback",
            }],
        }
        result = json.dumps(payload if valid_result else {**payload, "score": score + 1})
    return AssessmentAttempt(
        student_id=student_id, grade=5, term=1, subject=subject, topic=topic, difficulty="Medium",
        question_count=1, questions_json="[]", student_answers_json="[]", result_json=result,
        score=score, total_marks=total, status=status, submission_version=1, marking_version=1,
        submitted_at=when - timedelta(hours=2), marking_completed_at=when - timedelta(hours=1),
        released_at=when if status == "released" else None, created_at=when - timedelta(days=1),
    )


def test_released_only_macro_average_grouping_and_data_quality(client: TestClient):
    parent, student, learner = _family(client, "Analytics")
    with SessionLocal() as db:
        db.add_all([
            _attempt(student["id"], 1, 2, days=1),
            _attempt(student["id"], 9, 10, days=2),
            _attempt(student["id"], 0, 10, days=3, topic="Numbers"),
            _attempt(student["id"], 10, 10, status="marked", days=4),
            _attempt(student["id"], 1, 0, days=5),
            _attempt(student["id"], 5, 10, days=6, valid_result=False),
        ])
        db.commit()

    headers = _headers(learner["access_token"])
    summary = client.get("/progress/learner/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.headers["cache-control"] == "no-store"
    assert summary.json()["completed_assessments"] == 3
    assert summary.json()["average_percentage"] == 46.67
    assert summary.json()["latest_percentage"] == 0
    assert summary.json()["data_quality"] == {
        "included_released_assessments": 3, "excluded_unreleased": 0,
        "excluded_invalid_marks": 2, "excluded_legacy_unreconciled": 1,
    }
    subjects = client.get("/progress/learner/subjects", headers=headers).json()["items"]
    assert subjects == [{
        "subject": "Mathematics", "strand": None, "average_percentage": 46.67,
        "assessment_count": 3, "latest_percentage": 0.0,
        "last_released_at": "2026-01-13T09:00:00Z", "classification": "needs_practice",
    }]
    strands = client.get("/progress/learner/strands", headers=headers).json()["items"]
    assert [(item["strand"], item["assessment_count"]) for item in strands] == [("Fractions", 2), ("Numbers", 1)]
    assert all(item["classification"] == "insufficient_data" for item in strands)
    assert client.get(f"/progress/parent/learners/{student['id']}/summary", headers=_headers(parent["access_token"])).json()["average_percentage"] == 46.67


def test_history_filters_stable_cursor_trend_and_activity(client: TestClient):
    _, student, learner = _family(client, "History")
    with SessionLocal() as db:
        for day, score in enumerate((2, 4, 6, 8, 10), start=1):
            db.add(_attempt(student["id"], score, 10, days=day, topic="Numbers"))
        db.commit()
    headers = _headers(learner["access_token"])
    first = client.get("/progress/learner/assessments?limit=2", headers=headers).json()
    second = client.get(f"/progress/learner/assessments?limit=2&cursor={first['next_cursor']}", headers=headers).json()
    assert [item["percentage"] for item in first["items"]] == [100, 80]
    assert [item["percentage"] for item in second["items"]] == [60, 40]
    assert not ({item["assessment_id"] for item in first["items"]} & {item["assessment_id"] for item in second["items"]})
    assert client.get("/progress/learner/assessments?cursor=not-a-cursor", headers=headers).status_code == 422
    filtered = client.get("/progress/learner/assessments?subject=English", headers=headers).json()
    assert filtered == {"items": [], "next_cursor": None}
    trend = client.get("/progress/learner/trend?dimension=strand&key=Numbers&subject=Mathematics", headers=headers).json()
    assert trend["status"] == "available"
    assert trend["delta_percentage_points"] == 40
    assert trend["direction"] == "improving"
    activity = client.get("/progress/learner/activity?limit=2", headers=headers).json()
    assert all(item["kind"] == "assessment_released" for item in activity["items"])


def test_parent_sibling_cross_parent_and_legacy_security(client: TestClient):
    parent_a, student_a, learner_a = _family(client, "Owner")
    sibling = client.post(
        "/students", json={"name": "Sibling", "grade": 6}, headers=_headers(parent_a["access_token"]),
    ).json()
    parent_b, _, _ = _family(client, "Other")
    with SessionLocal() as db:
        db.add_all([_attempt(student_a["id"], 8, 10), _attempt(sibling["id"], 1, 10)])
        db.commit()
    owner_headers = _headers(parent_a["access_token"])
    assert client.get(f"/progress/parent/learners/{student_a['id']}/summary", headers=owner_headers).json()["average_percentage"] == 80
    for suffix in ("assessments", "subjects", "strands", "activity"):
        assert client.get(f"/progress/parent/learners/{student_a['id']}/{suffix}", headers=owner_headers).status_code == 200
    assert client.get(f"/progress/parent/learners/{sibling['id']}/summary", headers=owner_headers).json()["average_percentage"] == 10
    assert client.get(f"/progress/parent/learners/{student_a['id']}/summary", headers=_headers(parent_b["access_token"])).status_code == 404
    assert client.get(f"/progress/parent/learners/999999/summary", headers=_headers(parent_b["access_token"])).status_code == 404
    assert client.get(f"/progress/parent/learners/{sibling['id']}/summary", headers=_headers(learner_a["access_token"])).status_code == 403
    assert client.get("/progress/summary", headers=owner_headers).status_code == 410
    legacy = client.get(f"/progress/student/{student_a['id']}", headers=owner_headers)
    assert legacy.status_code == 200
    assert legacy.json()["attempts_count"] == 1


def test_revoked_learner_session_cannot_read_progress(client: TestClient):
    _, _, learner = _family(client, "Revoked")
    headers = _headers(learner["access_token"])
    assert client.get("/progress/learner/summary", headers=headers).status_code == 200
    assert client.post("/auth/learner/logout", headers=headers).status_code == 204
    assert client.get("/progress/learner/summary", headers=headers).status_code == 401
