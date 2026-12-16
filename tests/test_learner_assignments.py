import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.config import get_settings
from backend.app.database import SessionLocal
from backend.app.models import (
    AssessmentAttempt,
    Assignment,
    AssignmentAuditEvent,
    LearnerSession,
)
from backend.app.security import _encode_jwt


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _parent(client: TestClient, label: str) -> dict:
    response = client.post(
        "/auth/register-parent",
        json={"full_name": f"{label} Parent", "email": f"{uuid4().hex}@example.com", "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()


def _learner_for_parent(client: TestClient, parent: dict, label: str, grade: int = 5) -> tuple[dict, dict]:
    student_response = client.post(
        "/students",
        json={"name": f"{label} Learner", "grade": grade},
        headers=_headers(parent["access_token"]),
    )
    assert student_response.status_code == 200
    student = student_response.json()
    assert client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "246810"},
        headers=_headers(parent["access_token"]),
    ).status_code == 200
    handoff = client.post(
        f"/students/{student['id']}/learner-handoff", headers=_headers(parent["access_token"])
    ).json()
    learner_response = client.post(
        "/auth/learner/redeem", json={"challenge": handoff["challenge"], "pin": "246810"}
    )
    assert learner_response.status_code == 200
    return student, learner_response.json()


def _family(client: TestClient, label: str, grade: int = 5) -> tuple[dict, dict, dict]:
    parent = _parent(client, label)
    student, learner = _learner_for_parent(client, parent, label, grade)
    return parent, student, learner


def _draft(client: TestClient, parent: dict, student: dict, **overrides) -> dict:
    payload = {
        "request_id": f"create_{uuid4().hex}",
        "student_id": student["id"],
        "term": 1,
        "subject": "Mathematics",
        "strand": "Fractions",
        "difficulty": "Medium",
        "question_count": 5,
        "title": "Fractions practice",
        "instructions": "Show your working clearly.",
    }
    payload.update(overrides)
    response = client.post("/parent/assignments", json=payload, headers=_headers(parent["access_token"]))
    assert response.status_code == 201, response.text
    return response.json()


def _publish(client: TestClient, parent: dict, draft: dict) -> dict:
    response = client.post(
        f"/parent/assignments/{draft['id']}/publish",
        json={"request_id": f"publish_{uuid4().hex}", "expected_version": draft["version"]},
        headers=_headers(parent["access_token"]),
    )
    assert response.status_code == 200, response.text
    return response.json()


def _published(client: TestClient, parent: dict, student: dict, **overrides) -> dict:
    return _publish(client, parent, _draft(client, parent, student, **overrides))


def _start(client: TestClient, learner: dict, assignment_id: int, request_id: str | None = None):
    return client.post(
        f"/learner/assignments/{assignment_id}/start",
        json={"request_id": request_id or f"start_{uuid4().hex}"},
        headers=_headers(learner["access_token"]),
    )


def _assessment(client: TestClient, learner: dict, assessment_id: int) -> dict:
    response = client.get(f"/revision/learner/{assessment_id}", headers=_headers(learner["access_token"]))
    assert response.status_code == 200, response.text
    return response.json()


def _answers(assessment: dict) -> list[dict]:
    return [
        {"question_id": question["id"], "answer": f"Complete answer {question['id']}"}
        for question in assessment["questions"]
    ]


def test_learner_assignment_authentication_and_session_enforcement(client: TestClient):
    parent, student, learner = _family(client, "Auth")
    empty = client.get("/learner/assignments", headers=_headers(learner["access_token"]))
    assert empty.status_code == 200 and empty.json() == {"items": [], "next_cursor": None}
    _published(client, parent, student)
    assert client.get("/learner/assignments").status_code == 401
    assert client.get("/learner/assignments", headers=_headers(parent["access_token"])).status_code == 403
    assert client.get("/learner/assignments", headers=_headers(learner["access_token"])).status_code == 200

    with SessionLocal() as db:
        session = db.scalar(
            select(LearnerSession).where(LearnerSession.user_id == learner["user"]["id"])
        )
        assert session is not None
        settings = get_settings()
        token_payload = {
            "sub": str(learner["user"]["id"]),
            "role": "learner",
            "student_id": student["id"],
            "aud": "digital-kids-learner",
            "token_type": "learner_access",
            "jti": session.token_id,
            "credential_version": session.credential_version,
            "exp": int((datetime.now(timezone.utc) - timedelta(seconds=1)).timestamp()),
        }
        expired_token = _encode_jwt(token_payload, settings.jwt_secret_key or "", settings.jwt_algorithm)
        wrong_audience_token = _encode_jwt(
            {**token_payload, "aud": "digital-kids-api", "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp())},
            settings.jwt_secret_key or "",
            settings.jwt_algorithm,
        )
        session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get("/learner/assignments", headers=_headers(expired_token)).status_code == 401
    assert client.get("/learner/assignments", headers=_headers(wrong_audience_token)).status_code == 401
    assert client.get("/learner/assignments", headers=_headers(learner["access_token"])).status_code == 401

    _, _, revocable = _family(client, "Revoked")
    revocable_headers = _headers(revocable["access_token"])
    assert client.post("/auth/learner/logout", headers=revocable_headers).status_code == 204
    assert client.get("/learner/assignments", headers=revocable_headers).status_code == 401


def test_learner_list_visibility_filters_pagination_and_overdue(client: TestClient):
    parent = _parent(client, "Directory")
    student, learner = _learner_for_parent(client, parent, "Directory")
    sibling, _ = _learner_for_parent(client, parent, "Sibling")
    other_parent, other_student, _ = _family(client, "Other")

    hidden_draft = _draft(client, parent, student, title="Hidden draft")
    cancelled_draft = client.post(
        f"/parent/assignments/{hidden_draft['id']}/cancel",
        json={"request_id": f"cancel_{uuid4().hex}", "expected_version": hidden_draft["version"]},
        headers=_headers(parent["access_token"]),
    )
    assert cancelled_draft.status_code == 200
    math_one = _published(client, parent, student, title="Math one")
    math_two = _published(client, parent, student, title="Math two")
    english = _published(client, parent, student, title="English", subject="English", strand="Reading")
    cancelled = _published(client, parent, student, title="Cancelled history")
    cancelled_response = client.post(
        f"/parent/assignments/{cancelled['id']}/cancel",
        json={"request_id": f"cancel_{uuid4().hex}", "expected_version": cancelled["version"]},
        headers=_headers(parent["access_token"]),
    )
    assert cancelled_response.status_code == 200
    _published(client, parent, sibling, title="Sibling assignment")
    _published(client, other_parent, other_student, title="Other family assignment")

    tied_time = datetime(2030, 1, 1, tzinfo=timezone.utc)
    with SessionLocal() as db:
        for assignment_id in (math_one["id"], math_two["id"], english["id"]):
            assignment = db.get(Assignment, assignment_id)
            assert assignment is not None
            assignment.published_at = tied_time
        overdue = db.get(Assignment, math_one["id"])
        assert overdue is not None
        overdue.due_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
        db.commit()

    headers = _headers(learner["access_token"])
    first = client.get("/learner/assignments?limit=2", headers=headers)
    assert first.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    second = client.get(
        "/learner/assignments",
        params={"limit": 2, "cursor": first.json()["next_cursor"]},
        headers=headers,
    )
    assert first.json()["next_cursor"]
    assert second.json()["next_cursor"] is None
    items = first.json()["items"] + second.json()["items"]
    assert {item["id"] for item in items} == {math_one["id"], math_two["id"], english["id"], cancelled["id"]}
    assert len({item["id"] for item in items}) == 4
    assert all("student_id" not in item and "learner_name" not in item for item in items)
    assert client.get("/learner/assignments?subject=English", headers=headers).json()["items"][0]["id"] == english["id"]
    assert {item["id"] for item in client.get("/learner/assignments?status=cancelled", headers=headers).json()["items"]} == {cancelled["id"]}
    overdue_items = client.get("/learner/assignments?due=overdue", headers=headers).json()["items"]
    assert [item["id"] for item in overdue_items] == [math_one["id"]]
    assert overdue_items[0]["is_overdue"] is True
    assert client.get("/learner/assignments?status=draft", headers=headers).status_code == 422
    assert client.get("/learner/assignments?due=expired", headers=headers).status_code == 422
    assert client.get("/learner/assignments?cursor=not-a-cursor", headers=headers).status_code == 422
    assert client.get("/learner/assignments?subject=%20%20", headers=headers).status_code == 422


def test_learner_detail_is_scoped_safe_and_validates_linkage(client: TestClient):
    parent, student, learner = _family(client, "Detail")
    sibling, sibling_learner = _learner_for_parent(client, parent, "Detail Sibling")
    unpublished = _draft(client, parent, student, title="Unpublished detail")
    published = _published(client, parent, student)
    headers = _headers(learner["access_token"])

    detail = client.get(f"/learner/assignments/{published['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.headers["cache-control"] == "no-store"
    body = detail.json()
    assert body["allowed_actions"] == ["start"]
    assert body["assessment_id"] == published["assessment_id"]
    serialized = json.dumps(body).lower()
    for forbidden in ("parent_id", "learner_name", "audit", "expected_answer", "marking_guide", "result", "score", "review_path"):
        assert forbidden not in serialized
    assert client.get(f"/learner/assignments/{unpublished['id']}", headers=headers).status_code == 404
    assert client.get(f"/learner/assignments/{published['id']}", headers=_headers(sibling_learner["access_token"])).status_code == 404
    assert client.get("/learner/assignments/999999", headers=headers).status_code == 404

    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, published["assessment_id"])
        assert attempt is not None
        attempt.student_id = sibling["id"]
        db.commit()
    assert client.get(f"/learner/assignments/{published['id']}", headers=headers).status_code == 503
    assert client.get(f"/revision/learner/{published['assessment_id']}", headers=headers).status_code == 503


def test_start_is_atomic_retry_safe_and_reuses_one_assessment(client: TestClient):
    parent, student, learner = _family(client, "Start")
    published = _published(client, parent, student)
    before = _assessment(client, learner, published["assessment_id"])
    first_key = f"start_{uuid4().hex}"
    first = _start(client, learner, published["id"], first_key)
    same_key = _start(client, learner, published["id"], first_key)
    new_key = _start(client, learner, published["id"], f"start_{uuid4().hex}")
    assert first.status_code == same_key.status_code == new_key.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    assert first.json()["assignment"]["status"] == "started"
    assert first.json()["assignment"]["allowed_actions"] == ["continue"]
    assert first.json()["assessment_id"] == published["assessment_id"]
    assert first.json()["practice_path"] == f"/learner/practice/{published['assessment_id']}"
    after = _assessment(client, learner, published["assessment_id"])
    assert after["questions"] == before["questions"]
    assert after["answers"] is None
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 1
        assignment = db.get(Assignment, published["id"])
        assert assignment is not None and assignment.start_request_id == first_key
        assert db.scalar(
            select(func.count(AssignmentAuditEvent.id)).where(
                AssignmentAuditEvent.assignment_id == published["id"],
                AssignmentAuditEvent.event_type == "assignment_started",
            )
        ) == 1

    second = _published(client, parent, student, title="Second start target")
    assert _start(client, learner, second["id"], first_key).status_code == 409


def test_concurrent_start_and_late_start_are_safe(client: TestClient):
    parent, student, learner = _family(client, "Concurrent Start")
    published = _published(client, parent, student)
    with SessionLocal() as db:
        assignment = db.get(Assignment, published["id"])
        assert assignment is not None
        assignment.due_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
        db.commit()

    def start_once():
        return _start(client, learner, published["id"], f"start_{uuid4().hex}")

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = [future.result() for future in [pool.submit(start_once), pool.submit(start_once)]]
    assert [response.status_code for response in responses] == [200, 200]
    assert all(response.json()["assignment"]["is_overdue"] is True for response in responses)
    assert {response.json()["assessment_id"] for response in responses} == {published["assessment_id"]}
    with SessionLocal() as db:
        events = db.scalars(
            select(AssignmentAuditEvent).where(
                AssignmentAuditEvent.assignment_id == published["id"],
                AssignmentAuditEvent.event_type == "assignment_started",
            )
        ).all()
        assert len(events) == 1
        assert json.loads(events[0].metadata_json or "{}")["late_start"] is True
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 1


def test_start_rejects_wrong_owner_role_and_ineligible_states(client: TestClient):
    parent, student, learner = _family(client, "State")
    other_parent, other_student, other_learner = _family(client, "State Other")
    draft = _draft(client, parent, student)
    published = _publish(client, parent, draft)
    assert _start(client, other_learner, published["id"]).status_code == 404
    assert client.post(
        f"/learner/assignments/{published['id']}/start",
        json={"request_id": f"start_{uuid4().hex}"},
        headers=_headers(parent["access_token"]),
    ).status_code == 403
    unpublished = _draft(client, parent, student, title="Unpublished")
    assert _start(client, learner, unpublished["id"]).status_code == 404
    assert client.post(
        f"/learner/assignments/{published['id']}/start",
        json={"request_id": f"start_{uuid4().hex}", "student_id": other_student["id"]},
        headers=_headers(learner["access_token"]),
    ).status_code == 422

    cancelled = _published(client, parent, student, title="Cancelled")
    cancelled_response = client.post(
        f"/parent/assignments/{cancelled['id']}/cancel",
        json={"request_id": f"cancel_{uuid4().hex}", "expected_version": cancelled["version"]},
        headers=_headers(parent["access_token"]),
    )
    assert cancelled_response.status_code == 200
    assert _start(client, learner, cancelled["id"]).status_code == 409
    cancelled_detail = client.get(
        f"/learner/assignments/{cancelled['id']}", headers=_headers(learner["access_token"])
    ).json()
    assert cancelled_detail["allowed_actions"] == [] and cancelled_detail["assessment_id"] is None
    assert client.get(
        f"/revision/learner/{cancelled['assessment_id']}", headers=_headers(learner["access_token"])
    ).status_code == 409
    assert client.post(
        f"/revision/learner/{cancelled['assessment_id']}/submit",
        json={"request_id": f"submit_{uuid4().hex}", "answers": []},
        headers=_headers(learner["access_token"]),
    ).status_code == 409

    submitted = _published(client, parent, student, title="Submitted")
    assessment = _assessment(client, learner, submitted["assessment_id"])
    assert client.post(
        f"/revision/learner/{submitted['assessment_id']}/submit",
        json={"request_id": f"submit_{uuid4().hex}", "answers": _answers(assessment)},
        headers=_headers(learner["access_token"]),
    ).status_code == 200
    assert _start(client, learner, submitted["id"]).status_code == 409

    missing = _published(client, other_parent, other_student, title="Broken")
    with SessionLocal() as db:
        assignment = db.get(Assignment, missing["id"])
        assert assignment is not None
        assignment.assessment_id = None
        db.commit()
    assert _start(client, other_learner, missing["id"]).status_code == 503


def test_linked_lifecycle_reuses_submission_marking_feedback_and_progress(client: TestClient):
    parent, student, learner = _family(client, "Lifecycle Integration")
    published = _published(client, parent, student)
    assert _start(client, learner, published["id"]).status_code == 200
    assessment = _assessment(client, learner, published["assessment_id"])
    learner_headers = _headers(learner["access_token"])
    answers = _answers(assessment)
    request_id = f"submit_{uuid4().hex}"
    first = client.post(
        f"/revision/learner/{published['assessment_id']}/submit",
        json={"request_id": request_id, "answers": answers},
        headers=learner_headers,
    )
    replay = client.post(
        f"/revision/learner/{published['assessment_id']}/submit",
        json={"request_id": request_id, "answers": answers},
        headers=learner_headers,
    )
    assert first.status_code == replay.status_code == 200
    submitted_detail = client.get(
        f"/learner/assignments/{published['id']}", headers=learner_headers
    ).json()
    assert submitted_detail["status"] == "submitted"
    assert submitted_detail["next_action"] == "view_submission"
    assert submitted_detail["feedback_available"] is False

    parent_headers = _headers(parent["access_token"])
    assert client.post(
        f"/revision/parent/assessments/{published['assessment_id']}/mark",
        json={"request_id": f"mark_{uuid4().hex}"}, headers=parent_headers,
    ).status_code == 200
    assert client.post(
        f"/revision/parent/assessments/{published['assessment_id']}/review",
        json={"request_id": f"review_{uuid4().hex}"}, headers=parent_headers,
    ).status_code == 200
    assert client.post(
        f"/revision/parent/assessments/{published['assessment_id']}/release",
        json={"request_id": f"release_{uuid4().hex}"}, headers=parent_headers,
    ).status_code == 200
    completed = client.get(f"/learner/assignments/{published['id']}", headers=learner_headers).json()
    assert completed["status"] == "completed"
    assert completed["next_action"] == "view_feedback"
    assert completed["feedback_available"] is True
    assert _start(client, learner, published["id"]).status_code == 409
    assert client.get(
        f"/revision/learner/{published['assessment_id']}/feedback", headers=learner_headers
    ).status_code == 200
    progress = client.get("/progress/learner/summary", headers=learner_headers)
    assert progress.status_code == 200
    assert progress.json()["completed_assessments"] == 1
    assert progress.json()["data_quality"]["included_released_assessments"] == 1

    standalone = client.post(
        "/revision/learner/generate",
        json={
            "request_id": f"standalone_{uuid4().hex}",
            "term": 1,
            "subject": "Mathematics",
            "strand": "Numbers",
            "difficulty": "Easy",
            "question_count": 5,
        },
        headers=learner_headers,
    )
    assert standalone.status_code == 200
    assert standalone.json()["assessment_id"] != published["assessment_id"]
