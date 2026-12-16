from datetime import datetime, timezone

from backend.app.database import SessionLocal
from backend.app.models import (
    AIUsageEvent,
    AssessmentAttempt,
    SecurityAuditEvent,
    Student,
    User,
)
from backend.app.security import ADMIN_ROLE, create_parent_access_token, hash_password
from scripts.create_admin import create_admin


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _admin(client) -> tuple[User, str]:
    with SessionLocal() as db:
        user = User(
            full_name="Operations Admin",
            email="admin@example.test",
            password_hash=hash_password("AdminPassword123!"),
            role=ADMIN_ROLE,
        )
        db.add(user)
        db.flush()
        token, _ = create_parent_access_token(db, user, "pytest")
        db.commit()
        db.refresh(user)
        user_id = user.id
    response = client.get("/auth/me", headers=_headers(token))
    assert response.status_code == 200
    with SessionLocal() as db:
        return db.get(User, user_id), token


def _parent(client, name: str = "Test Parent") -> dict:
    response = client.post(
        "/auth/register-parent",
        json={
            "full_name": name,
            "email": f"{name.lower().replace(' ', '.')}@example.test",
            "password": "ParentPassword123!",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_admin_authorization_is_role_separated_and_dashboard_is_real(client):
    parent = _parent(client)
    _, token = _admin(client)

    assert client.get("/admin/dashboard").status_code == 401
    assert (
        client.get(
            "/admin/dashboard", headers=_headers(parent["access_token"])
        ).status_code
        == 403
    )
    response = client.get("/admin/dashboard?period=today", headers=_headers(token))
    assert response.status_code == 200
    assert response.json()["parents_total"] == 1
    assert response.json()["ai_requests"] == 0
    assert response.json()["estimated_cost"] is None


def test_parent_directory_suspend_reactivate_invalidates_sessions_and_preserves_history(
    client,
):
    parent_auth = _parent(client, "Managed Parent")
    parent_id = parent_auth["user"]["id"]
    _, admin_token = _admin(client)
    with SessionLocal() as db:
        student = Student(parent_id=parent_id, name="Safe Learner", grade=5)
        db.add(student)
        db.flush()
        learner = User(
            full_name="Safe Learner",
            username="safe-learner",
            email=None,
            password_hash=hash_password("LearnerPassword123!"),
            role="learner",
            parent_id=parent_id,
            student_id=student.id,
            learner_access_enabled=True,
        )
        db.add(learner)
        db.flush()
        attempt = AssessmentAttempt(
            student_id=student.id,
            grade=5,
            term=1,
            subject="Mathematics",
            topic="Numbers",
            difficulty="Easy",
            question_count=1,
            questions_json="[]",
        )
        db.add(attempt)
        db.commit()
        student_id, attempt_id = student.id, attempt.id

    page = client.get(
        "/admin/parents?search=managed&limit=1", headers=_headers(admin_token)
    )
    assert page.status_code == 200
    item = page.json()["items"][0]
    assert item["learner_count"] == 1
    invalid = client.post(
        f"/admin/parents/{parent_id}/suspend",
        json={
            "reason": "short",
            "expected_version": item["status_version"],
            "confirm": True,
        },
        headers=_headers(admin_token),
    )
    assert invalid.status_code == 422
    suspended = client.post(
        f"/admin/parents/{parent_id}/suspend",
        json={
            "reason": "Authorized safety review",
            "expected_version": item["status_version"],
            "confirm": True,
        },
        headers=_headers(admin_token),
    )
    assert suspended.status_code == 200
    assert suspended.json()["is_active"] is False
    assert (
        client.get(
            "/auth/me", headers=_headers(parent_auth["access_token"])
        ).status_code
        == 401
    )
    with SessionLocal() as db:
        assert db.get(User, parent_id).is_active is False
        learner = db.query(User).filter(User.student_id == student_id).one()
        assert learner.is_active is False
        assert db.get(AssessmentAttempt, attempt_id) is not None

    conflict = client.post(
        f"/admin/parents/{parent_id}/reactivate",
        json={
            "reason": "Authorized review complete",
            "expected_version": item["status_version"],
            "confirm": True,
        },
        headers=_headers(admin_token),
    )
    assert conflict.status_code == 409
    reactivated = client.post(
        f"/admin/parents/{parent_id}/reactivate",
        json={
            "reason": "Authorized review complete",
            "expected_version": suspended.json()["status_version"],
            "confirm": True,
        },
        headers=_headers(admin_token),
    )
    assert reactivated.status_code == 200
    with SessionLocal() as db:
        learner = db.query(User).filter(User.student_id == student_id).one()
        assert learner.is_active is True
        events = (
            db.query(SecurityAuditEvent)
            .filter(SecurityAuditEvent.target_user_id == parent_id)
            .all()
        )
        assert {event.event_type for event in events} >= {
            "parent_suspended",
            "parent_reactivated",
        }


def test_settings_are_typed_environment_bounded_audited_and_concurrency_safe(client):
    _, token = _admin(client)
    response = client.get("/admin/settings", headers=_headers(token))
    assert response.status_code == 200
    settings = response.json()
    assert settings["effective_live_ai_enabled"] is False

    forbidden = client.patch(
        "/admin/settings",
        json={
            "expected_version": settings["version"],
            "reason": "Attempt deployment override",
            "confirm_sensitive_change": True,
            "runtime_live_ai_enabled": True,
        },
        headers=_headers(token),
    )
    assert forbidden.status_code == 409
    updated = client.patch(
        "/admin/settings",
        json={
            "expected_version": settings["version"],
            "reason": "Lower operational quota",
            "confirm_sensitive_change": False,
            "max_ai_requests_per_learner_per_day": 3,
        },
        headers=_headers(token),
    )
    assert updated.status_code == 200
    assert updated.json()["max_ai_requests_per_learner_per_day"] == 3
    stale = client.patch(
        "/admin/settings",
        json={
            "expected_version": settings["version"],
            "reason": "Stale concurrent update",
            "max_ai_requests_per_learner_per_day": 2,
        },
        headers=_headers(token),
    )
    assert stale.status_code == 409
    with SessionLocal() as db:
        assert (
            db.query(SecurityAuditEvent)
            .filter(SecurityAuditEvent.event_type == "system_settings_changed")
            .count()
            == 1
        )


def test_ai_usage_keeps_unavailable_cost_distinct_from_zero_and_audit_is_safe(client):
    admin, token = _admin(client)
    with SessionLocal() as db:
        db.add(
            AIUsageEvent(
                operation_type="ai_marking",
                request_reference="safe-request-reference",
                parent_id=None,
                student_id=None,
                model="deterministic-mock",
                prompt_version="v1",
                provider_status="success",
                input_tokens=None,
                output_tokens=None,
                provider_attempts=1,
                estimated_cost=None,
                created_at=datetime.now(timezone.utc),
            )
        )
        db.add(
            SecurityAuditEvent(
                event_type="admin_access",
                outcome="success",
                actor_user_id=admin.id,
                target_type="operations",
                metadata_json='{"reason":"routine review","token":"must-not-leak"}',
            )
        )
        db.commit()
    usage = client.get("/admin/ai-usage", headers=_headers(token))
    assert usage.status_code == 200
    assert usage.json()["estimated_cost"] is None
    assert usage.json()["usage_complete"] is False
    audit = client.get("/admin/audit?event_type=admin_access", headers=_headers(token))
    assert audit.status_code == 200
    serialized = str(audit.json())
    assert "must-not-leak" not in serialized
    assert "routine review" in serialized


def test_admin_provisioning_refuses_silent_promotion(client):
    _parent(client, "Existing Identity")
    try:
        create_admin("Wrong", "existing.identity@example.test", "AdminPassword123!")
    except ValueError as error:
        assert "automatic promotion is forbidden" in str(error)
    else:
        raise AssertionError("Existing parent was silently promoted")
