from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.config import get_settings
from backend.app.services.security_email import drain_fake_outbox


PASSWORD = "SafePassword123"


def register_parent(client: TestClient, label: str = "Security Parent") -> dict:
    response = client.post("/auth/register-parent", json={
        "full_name": label,
        "email": f"security-{uuid4().hex}@example.com",
        "password": PASSWORD,
    })
    assert response.status_code == 201, response.text
    return response.json()


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_student(client: TestClient, token: str, name: str = "Privacy Learner") -> dict:
    response = client.post("/students", headers=headers(token), json={"name": name, "grade": 5, "age_group": "10-12"})
    assert response.status_code == 200, response.text
    return response.json()


def test_parent_logout_revokes_server_session(client: TestClient):
    parent = register_parent(client)
    token = parent["access_token"]
    sessions = client.get("/auth/sessions", headers=headers(token))
    assert sessions.status_code == 200
    assert sessions.json()[0]["current"] is True

    assert client.post("/auth/logout", headers=headers(token)).status_code == 204
    assert client.get("/auth/me", headers=headers(token)).status_code == 401


def test_revoke_all_invalidates_all_parent_sessions(client: TestClient):
    parent = register_parent(client)
    email = parent["user"]["email"]
    second = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()

    response = client.post(
        "/auth/sessions/actions/revoke-all",
        headers=headers(second["access_token"]),
        json={"parent_password": PASSWORD},
    )
    assert response.status_code == 204
    assert client.get("/auth/me", headers=headers(parent["access_token"])).status_code == 401
    assert client.get("/auth/me", headers=headers(second["access_token"])).status_code == 401


def test_password_reset_is_generic_single_use_and_revokes_sessions(client: TestClient):
    drain_fake_outbox()
    parent = register_parent(client)
    email = parent["user"]["email"]
    known = client.post("/auth/forgot-password", json={"email": email})
    unknown = client.post("/auth/forgot-password", json={"email": f"unknown-{uuid4().hex}@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()

    messages = drain_fake_outbox()
    assert len(messages) == 1
    token = parse_qs(urlparse(messages[0].reset_url).query)["token"][0]
    reset = client.post("/auth/reset-password", json={"token": token, "new_password": "NewSafePassword456"})
    assert reset.status_code == 200
    assert client.post("/auth/reset-password", json={"token": token, "new_password": "OtherPassword789"}).status_code == 400
    assert client.get("/auth/me", headers=headers(parent["access_token"])).status_code == 401
    assert client.post("/auth/login", json={"email": email, "password": "NewSafePassword456"}).status_code == 200


def test_consent_is_versioned_owned_and_withdrawable(client: TestClient):
    parent = register_parent(client)
    token = parent["access_token"]
    student = create_student(client, token)
    notice = client.get("/privacy/notice").json()
    body = {
        "student_id": student["id"],
        "parent_password": PASSWORD,
        "guardian_declaration": True,
        "privacy_notice_version": notice["privacy_notice_version"],
        "consent_statement_version": notice["consent_statement_version"],
        "purposes": ["learner_profile", "academic_learning", "learning_history", "external_ai"],
    }
    granted = client.post("/parent/privacy/consents", headers=headers(token), json=body)
    assert granted.status_code == 201, granted.text
    assert granted.json()["verification_status"] == "self_attested"
    assert "academic_learning" in granted.json()["active_purposes"]

    other = register_parent(client, "Other Parent")
    cross_parent = client.post("/parent/privacy/consents", headers=headers(other["access_token"]), json=body)
    assert cross_parent.status_code == 404

    withdrawn = client.post("/parent/privacy/consents/withdraw", headers=headers(token), json={
        "student_id": student["id"], "parent_password": PASSWORD, "purposes": ["academic_learning"],
    })
    assert withdrawn.status_code == 200
    assert "academic_learning" not in withdrawn.json()["active_purposes"]


def test_server_blocks_learning_without_required_consent(client: TestClient, monkeypatch):
    enforced = get_settings().model_copy(update={"app_env": "development", "guardian_consent_enforcement": True})
    monkeypatch.setattr("backend.app.services.security_controls.get_settings", lambda: enforced)
    parent = register_parent(client)
    parent_token = parent["access_token"]
    student = create_student(client, parent_token)
    assert client.post(
        f"/students/{student['id']}/learner-pin",
        headers=headers(parent_token),
        json={"parent_password": PASSWORD, "pin": "123456"},
    ).status_code == 200
    handoff = client.post(f"/students/{student['id']}/learner-handoff", headers=headers(parent_token)).json()
    learner = client.post("/auth/learner/redeem", json={"challenge": handoff["challenge"], "pin": "123456"}).json()
    learner_token = learner["access_token"]
    assert client.get("/revision/learner/options", headers=headers(learner_token)).status_code == 403
    assert client.post(
        "/learning/coding",
        headers=headers(learner_token),
        json={"grade": 5, "topic": "Variables", "lesson_minutes": 20},
    ).status_code == 403
    assert client.post(
        "/revision/generate",
        headers=headers(parent_token),
        json={
            "student_id": student["id"], "term": 1, "subject": "Mathematics",
            "topic": "Numbers", "difficulty": "Easy", "question_count": 2,
        },
    ).status_code == 403

    notice = client.get("/privacy/notice").json()
    consent = client.post("/parent/privacy/consents", headers=headers(parent_token), json={
        "student_id": student["id"], "parent_password": PASSWORD, "guardian_declaration": True,
        "privacy_notice_version": notice["privacy_notice_version"],
        "consent_statement_version": notice["consent_statement_version"],
        "purposes": ["learner_profile", "academic_learning", "learning_history"],
    })
    assert consent.status_code == 201
    assert client.get("/revision/learner/options", headers=headers(learner_token)).status_code == 200
    assert client.post(
        "/learning/coding",
        headers=headers(learner_token),
        json={"grade": 5, "topic": "Variables", "lesson_minutes": 20},
    ).status_code == 200


def test_privacy_export_and_deletion_requests_are_household_scoped(client: TestClient):
    parent = register_parent(client)
    token = parent["access_token"]
    student = create_student(client, token)
    export_request = client.post("/parent/privacy/requests", headers=headers(token), json={
        "student_id": student["id"], "request_type": "learner_export", "parent_password": PASSWORD,
    })
    assert export_request.status_code == 201
    request_id = export_request.json()["id"]
    export = client.get(f"/parent/privacy/requests/{request_id}/export", headers=headers(token))
    assert export.status_code == 200
    assert export.json()["learner"]["id"] == student["id"]
    assert "password_hash" not in export.text

    other = register_parent(client, "Other Export Parent")
    assert client.get(f"/parent/privacy/requests/{request_id}/export", headers=headers(other["access_token"])).status_code == 404

    deletion = client.post("/parent/privacy/requests", headers=headers(token), json={
        "student_id": student["id"], "request_type": "learner_deletion", "parent_password": PASSWORD,
    })
    assert deletion.status_code == 201
    assert deletion.json()["status"] == "restricted"
    assert "pending" in deletion.json()["restriction_reason"].lower()


def test_openai_requests_disable_provider_storage(monkeypatch):
    from backend.app.services import openai_service

    captured: dict = {}

    class Response:
        output_text = '{"questions": []}'

    class Responses:
        def create(self, **kwargs):
            captured.update(kwargs)
            return Response()

    class Client:
        responses = Responses()

    monkeypatch.setattr(openai_service, "_client", lambda: Client())
    openai_service._responses_json_with_response("system", "user", "test", {"type": "object"})
    assert captured["store"] is False
