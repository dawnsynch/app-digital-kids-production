from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.database import SessionLocal
from backend.app.models import LearnerHandoff, LearnerSession, SecurityAuditEvent, User


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _parent(client: TestClient, label: str = "PIN Parent") -> dict:
    response = client.post(
        "/auth/register-parent",
        json={
            "full_name": label,
            "email": f"{label.lower().replace(' ', '-')}-{uuid4().hex}@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 201
    return response.json()


def _student(client: TestClient, parent: dict, name: str = "Secure Learner") -> dict:
    response = client.post(
        "/students",
        json={"name": name, "grade": 5, "age_group": "10-12"},
        headers=_headers(parent["access_token"]),
    )
    assert response.status_code == 200
    return response.json()


def _configure(client: TestClient, parent: dict, student: dict, pin: str = "246810") -> None:
    response = client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": pin},
        headers=_headers(parent["access_token"]),
    )
    assert response.status_code == 200


def _handoff(client: TestClient, parent: dict, student: dict) -> str:
    response = client.post(
        f"/students/{student['id']}/learner-handoff",
        headers=_headers(parent["access_token"]),
    )
    assert response.status_code == 200
    return response.json()["challenge"]


def _redeem(client: TestClient, challenge: str, pin: str = "246810") -> dict:
    response = client.post("/auth/learner/redeem", json={"challenge": challenge, "pin": pin})
    assert response.status_code == 200
    return response.json()


def _direct_login(client: TestClient, login_id: str, pin: str = "246810"):
    return client.post("/auth/learner/login", json={"login_id": login_id, "pin": pin})


def test_parent_configures_hashed_pin_with_reverification_and_ownership(client: TestClient):
    parent_a = _parent(client, "PIN Owner")
    parent_b = _parent(client, "Other Parent")
    student = _student(client, parent_a)

    wrong_password = client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "incorrect", "pin": "246810"},
        headers=_headers(parent_a["access_token"]),
    )
    assert wrong_password.status_code == 403
    assert wrong_password.json() == {"detail": "Unable to update learner access"}

    cross_parent = client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "246810"},
        headers=_headers(parent_b["access_token"]),
    )
    assert cross_parent.status_code == 404
    assert client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "1234"},
        headers=_headers(parent_a["access_token"]),
    ).status_code == 422

    _configure(client, parent_a, student)
    status = client.get(
        f"/students/{student['id']}/learner-access",
        headers=_headers(parent_a["access_token"]),
    )
    access = status.json()
    assert access["student_id"] == student["id"]
    assert access["pin_configured"] is True
    assert access["access_enabled"] is True
    assert access["independent_login_enabled"] is True
    assert access["login_id"].startswith("lk_")
    assert len(access["login_id"]) >= 20
    assert student["name"].lower().replace(" ", "") not in access["login_id"]

    with SessionLocal() as db:
        learner = db.scalar(select(User).where(User.student_id == student["id"]))
        assert learner is not None
        assert learner.learner_pin_hash
        assert "246810" not in learner.learner_pin_hash


def test_single_use_handoff_creates_scoped_learner_session(client: TestClient):
    parent = _parent(client)
    student = _student(client, parent)
    other_student = _student(client, parent, "Sibling Learner")
    _configure(client, parent, student)
    challenge = _handoff(client, parent, student)

    with SessionLocal() as db:
        stored = db.scalar(select(LearnerHandoff).where(LearnerHandoff.student_id == student["id"]))
        assert stored is not None
        assert stored.challenge_hash != challenge
        assert challenge not in stored.challenge_hash

    auth = _redeem(client, challenge)
    learner_headers = _headers(auth["access_token"])
    identity = client.get("/auth/learner/me", headers=learner_headers)
    assert identity.status_code == 200
    assert identity.json()["learner"]["id"] == student["id"]
    assert identity.json()["learner"]["name"] == student["name"]
    assert client.get(f"/students/{student['id']}", headers=learner_headers).status_code == 200
    assert client.get(f"/students/{other_student['id']}", headers=learner_headers).status_code == 403
    assert client.post("/students", json={"name": "Denied", "grade": 5}, headers=learner_headers).status_code == 403
    assert client.get("/auth/learner/me", headers=_headers(parent["access_token"])).status_code == 403
    assert client.post("/auth/learner/redeem", json={"challenge": challenge, "pin": "246810"}).status_code == 401
    with SessionLocal() as db:
        session = db.scalar(select(LearnerSession).where(LearnerSession.student_id == student["id"]))
        assert session is not None
        session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get("/auth/learner/me", headers=learner_headers).status_code == 401


def test_incorrect_pin_expired_handoff_and_cooldown_are_enforced(client: TestClient):
    parent = _parent(client)
    student = _student(client, parent)
    _configure(client, parent, student)
    challenge = _handoff(client, parent, student)

    for _ in range(5):
        invalid = client.post("/auth/learner/redeem", json={"challenge": challenge, "pin": "000000"})
        assert invalid.status_code == 401
        assert invalid.json() == {"detail": "Unable to sign in with that PIN"}
    cooldown = client.post("/auth/learner/redeem", json={"challenge": challenge, "pin": "246810"})
    assert cooldown.status_code == 429
    assert int(cooldown.headers["retry-after"]) >= 1

    fresh = _handoff(client, parent, student)
    with SessionLocal() as db:
        handoff = db.scalar(select(LearnerHandoff).where(LearnerHandoff.challenge_hash.is_not(None)).order_by(LearnerHandoff.id.desc()))
        assert handoff is not None
        handoff.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        learner = db.scalar(select(User).where(User.student_id == student["id"]))
        assert learner is not None
        learner.pin_locked_until = None
        db.commit()
    expired = client.post("/auth/learner/redeem", json={"challenge": fresh, "pin": "246810"})
    assert expired.status_code == 401
    assert expired.json() == {"detail": "This learner handoff is invalid or expired"}


def test_logout_and_pin_reset_revoke_server_side_sessions(client: TestClient):
    parent = _parent(client)
    student = _student(client, parent)
    _configure(client, parent, student)
    first = _redeem(client, _handoff(client, parent, student))
    first_headers = _headers(first["access_token"])
    assert client.get("/auth/learner/me", headers=first_headers).status_code == 200
    assert client.post("/auth/learner/logout", headers=first_headers).status_code == 204
    assert client.get("/auth/learner/me", headers=first_headers).status_code == 401

    second = _redeem(client, _handoff(client, parent, student))
    second_headers = _headers(second["access_token"])
    _configure(client, parent, student, pin="135790")
    assert client.get("/auth/learner/me", headers=second_headers).status_code == 401
    with SessionLocal() as db:
        sessions = db.scalars(select(LearnerSession).where(LearnerSession.student_id == student["id"])).all()
        assert sessions and all(session.revoked_at is not None for session in sessions)


def test_parent_disablement_revokes_sessions_and_future_handoffs(client: TestClient):
    parent = _parent(client)
    student = _student(client, parent)
    _configure(client, parent, student)
    auth = _redeem(client, _handoff(client, parent, student))
    learner_headers = _headers(auth["access_token"])

    disabled = client.post(
        f"/students/{student['id']}/learner-pin/disable",
        json={"parent_password": "password123"},
        headers=_headers(parent["access_token"]),
    )
    assert disabled.status_code == 200
    assert disabled.json()["access_enabled"] is False
    assert client.get("/auth/learner/me", headers=learner_headers).status_code == 401
    assert client.post(
        f"/students/{student['id']}/learner-handoff",
        headers=_headers(parent["access_token"]),
    ).status_code == 409


def test_independent_login_reuses_scoped_session_and_is_enumeration_safe(client: TestClient):
    parent = _parent(client, "Independent Parent")
    student = _student(client, parent, "Independent Learner")
    _configure(client, parent, student)
    access = client.get(
        f"/students/{student['id']}/learner-access",
        headers=_headers(parent["access_token"]),
    ).json()

    unknown = _direct_login(client, "lk_abcdefghijklmnopqrstuvwxyz", "000000")
    incorrect = _direct_login(client, access["login_id"], "000000")
    assert unknown.status_code == incorrect.status_code == 401
    assert unknown.json() == incorrect.json() == {
        "detail": "Unable to sign in with those learner credentials"
    }

    authenticated = _direct_login(client, access["login_id"])
    assert authenticated.status_code == 200
    learner_headers = _headers(authenticated.json()["access_token"])
    assert client.get("/auth/learner/me", headers=learner_headers).json()["learner"]["id"] == student["id"]
    assert client.get("/parent/dashboard", headers=learner_headers).status_code == 403
    assert client.get("/admin/dashboard", headers=learner_headers).status_code == 403

    with SessionLocal() as db:
        events = db.scalars(
            select(SecurityAuditEvent).where(SecurityAuditEvent.event_type == "learner_independent_login")
        ).all()
        assert {event.outcome for event in events} >= {"success", "failure"}
        assert all(access["login_id"] not in (event.metadata_json or "") for event in events)
        assert all("246810" not in (event.metadata_json or "") for event in events)


def test_pin_reset_rotation_policy_and_parent_revocation_invalidate_sessions(client: TestClient):
    parent = _parent(client, "Manage Login Parent")
    student = _student(client, parent, "Managed Login Learner")
    _configure(client, parent, student)
    parent_headers = _headers(parent["access_token"])
    first_status = client.get(f"/students/{student['id']}/learner-access", headers=parent_headers).json()
    first_login_id = first_status["login_id"]
    first_session = _direct_login(client, first_login_id).json()["access_token"]

    _configure(client, parent, student, pin="135790")
    assert client.get("/auth/learner/me", headers=_headers(first_session)).status_code == 401
    assert _direct_login(client, first_login_id, "246810").status_code == 401
    replacement = _direct_login(client, first_login_id, "135790")
    assert replacement.status_code == 200

    rotated = client.post(
        f"/students/{student['id']}/learner-login-id/rotate",
        headers=parent_headers,
        json={"parent_password": "password123"},
    )
    assert rotated.status_code == 200
    second_login_id = rotated.json()["login_id"]
    assert second_login_id != first_login_id
    assert _direct_login(client, first_login_id, "135790").status_code == 401
    second_session = _direct_login(client, second_login_id, "135790").json()["access_token"]
    assert client.get("/auth/learner/me", headers=_headers(replacement.json()["access_token"])).status_code == 401

    disabled = client.post(
        f"/students/{student['id']}/learner-independent-access",
        headers=parent_headers,
        json={"parent_password": "password123", "enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["independent_login_enabled"] is False
    assert client.get("/auth/learner/me", headers=_headers(second_session)).status_code == 401
    assert _direct_login(client, second_login_id, "135790").status_code == 403

    # Disabling independent login does not remove the accepted assisted flow.
    assisted = _redeem(client, _handoff(client, parent, student), pin="135790")
    assert client.get("/auth/learner/me", headers=_headers(assisted["access_token"])).status_code == 200

    enabled = client.post(
        f"/students/{student['id']}/learner-independent-access",
        headers=parent_headers,
        json={"parent_password": "password123", "enabled": True},
    )
    assert enabled.status_code == 200
    direct = _direct_login(client, second_login_id, "135790").json()["access_token"]
    revoked = client.post(
        f"/students/{student['id']}/learner-sessions/revoke",
        headers=parent_headers,
        json={"parent_password": "password123"},
    )
    assert revoked.status_code == 200
    assert client.get("/auth/learner/me", headers=_headers(direct)).status_code == 401


def test_independent_login_lockout_suspension_and_consent_restrictions(client: TestClient, monkeypatch):
    parent = _parent(client, "Restricted Parent")
    student = _student(client, parent, "Restricted Learner")
    _configure(client, parent, student)
    parent_headers = _headers(parent["access_token"])
    login_id = client.get(f"/students/{student['id']}/learner-access", headers=parent_headers).json()["login_id"]

    for _ in range(5):
        assert _direct_login(client, login_id, "000000").status_code == 401
    limited = _direct_login(client, login_id)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1

    with SessionLocal() as db:
        learner = db.scalar(select(User).where(User.student_id == student["id"]))
        assert learner
        learner.pin_locked_until = None
        learner.is_active = False
        db.commit()
    restricted = _direct_login(client, login_id)
    assert restricted.status_code == 403
    assert restricted.json() == {
        "detail": "Learner sign-in is unavailable. Ask a parent or guardian for help."
    }

    with SessionLocal() as db:
        learner = db.scalar(select(User).where(User.student_id == student["id"]))
        assert learner
        learner.is_active = True
        parent_user = db.get(User, learner.parent_id)
        assert parent_user
        parent_user.is_active = False
        db.commit()
    assert _direct_login(client, login_id).status_code == 403

    with SessionLocal() as db:
        learner = db.scalar(select(User).where(User.student_id == student["id"]))
        assert learner
        parent_user = db.get(User, learner.parent_id)
        assert parent_user
        parent_user.is_active = True
        db.commit()
    enforced = get_settings().model_copy(update={"app_env": "development", "guardian_consent_enforcement": True})
    monkeypatch.setattr("backend.app.services.security_controls.get_settings", lambda: enforced)
    blocked = _direct_login(client, login_id)
    assert blocked.status_code == 403
    assert blocked.json() == {
        "detail": "Learner sign-in is unavailable. Ask a parent or guardian for help."
    }
