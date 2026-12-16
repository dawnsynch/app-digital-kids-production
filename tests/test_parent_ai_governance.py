from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from backend.app.database import SessionLocal
from backend.app.models import (
    AIProviderAttempt,
    AIUsageEvent,
    AIUsageReservation,
    HouseholdAISetting,
    SecurityAuditEvent,
)
from backend.app.services.admin_controls import get_or_create_system_settings
from backend.app.services.ai_governance import (
    fail_ai_operation,
    finalize_ai_operation,
    reserve_ai_operation,
)


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def household(client, label: str = "AI Parent", learners: int = 2) -> tuple[dict, list[dict]]:
    parent = client.post("/auth/register-parent", json={
        "full_name": label, "email": f"{uuid4().hex}@example.test", "password": "ParentPassword123!",
    }).json()
    students = []
    for index in range(learners):
        response = client.post("/students", headers=headers(parent["access_token"]), json={
            "name": f"Learner {index + 1}", "grade": 5,
        })
        assert response.status_code == 200
        students.append(response.json())
    return parent, students


def test_parent_reads_and_updates_only_owned_ai_settings(client):
    parent, students = household(client)
    other, _ = household(client, "Other AI Parent", 1)
    token = parent["access_token"]
    settings = client.get("/parent/ai/settings", headers=headers(token))
    assert settings.status_code == 200
    assert len(settings.json()["learners"]) == 2
    learner = settings.json()["learners"][0]
    updated = client.patch(
        f"/parent/ai/settings/learners/{learner['student_id']}", headers=headers(token), json={
            "expected_version": learner["version"], "daily_academic_lesson_limit": 2,
            "daily_practice_limit": 3, "max_practice_questions": 5,
            "allow_self_directed_generation": True, "allow_bible_generation": False,
            "reason": "Age appropriate learning routine",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["daily_academic_lesson_limit"] == 2
    assert updated.json()["allow_bible_generation"] is False
    forbidden = client.patch(
        f"/parent/ai/settings/learners/{students[0]['id']}", headers=headers(other["access_token"]), json={
            "expected_version": updated.json()["version"], "daily_academic_lesson_limit": 1,
            "daily_practice_limit": 1, "max_practice_questions": 1,
            "allow_self_directed_generation": False, "allow_bible_generation": False,
            "reason": "Unauthorized household change",
        },
    )
    assert forbidden.status_code == 404
    with SessionLocal() as db:
        audit = db.scalar(select(SecurityAuditEvent).where(SecurityAuditEvent.event_type == "learner_ai_settings_changed"))
        assert audit is not None and "Age appropriate learning routine" in (audit.metadata_json or "")


def test_parent_limits_are_bounded_and_optimistic(client):
    parent, _ = household(client, learners=1)
    token = parent["access_token"]
    settings = client.get("/parent/ai/settings", headers=headers(token)).json()
    household_row = settings["household"]
    too_high = client.patch("/parent/ai/settings/household", headers=headers(token), json={
        "expected_version": household_row["version"],
        "daily_generation_limit": household_row["platform_daily_generation_maximum"] + 1,
        "daily_cost_ceiling_usd": None, "reason": "Attempt beyond platform maximum",
    })
    assert too_high.status_code == 422
    saved = client.patch("/parent/ai/settings/household", headers=headers(token), json={
        "expected_version": household_row["version"], "daily_generation_limit": 4,
        "daily_cost_ceiling_usd": None, "reason": "Shared family learning routine",
    })
    assert saved.status_code == 200
    stale = client.patch("/parent/ai/settings/household", headers=headers(token), json={
        "expected_version": household_row["version"], "daily_generation_limit": 3,
        "daily_cost_ceiling_usd": None, "reason": "Stale browser settings update",
    })
    assert stale.status_code == 409


def test_shared_household_reservation_is_atomic_across_two_learners(client):
    parent, students = household(client)
    parent_id = parent["user"]["id"]
    client.get("/parent/ai/settings", headers=headers(parent["access_token"]))
    with SessionLocal() as db:
        household_row = db.scalar(select(HouseholdAISetting).where(HouseholdAISetting.parent_id == parent_id))
        household_row.daily_generation_limit = 1
        db.commit()

    def reserve(student_id: int, request_id: str):
        try:
            return reserve_ai_operation(
                operation_type="academic_lesson_generation", request_reference=request_id,
                parent_id=parent_id, student_id=student_id, question_count=5,
            ).id
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda item: reserve(*item), [
            (students[0]["id"], "concurrent-a"), (students[1]["id"], "concurrent-b"),
        ]))
    assert sum(result == 429 for result in results) == 1
    assert sum(isinstance(result, int) and result != 429 for result in results) == 1
    with SessionLocal() as db:
        assert db.scalar(select(func.sum(AIUsageReservation.request_units)).where(AIUsageReservation.parent_id == parent_id)) == 1


def test_metering_records_cached_tokens_decimal_cost_and_provider_attempt(client):
    parent, students = household(client, learners=1)
    parent_id, student_id = parent["user"]["id"], students[0]["id"]
    with SessionLocal() as db:
        settings = get_or_create_system_settings(db)
        settings.pricing_version = "test-pricing-v1"
        settings.input_cost_per_million = Decimal("2")
        settings.cached_input_cost_per_million = Decimal("1")
        settings.output_cost_per_million = Decimal("4")
        db.commit()
    reservation = reserve_ai_operation(
        operation_type="practice_question_generation", request_reference="metered-request",
        parent_id=parent_id, student_id=student_id, question_count=5,
    )
    with SessionLocal() as db:
        event = finalize_ai_operation(
            db, reservation_id=reservation.id, operation_type="practice_question_generation",
            request_reference="metered-request", parent_id=parent_id, student_id=student_id,
            metadata={"model": "test-model", "token_usage": {
                "input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 500,
            }, "provider_request_id": "provider-safe-id"},
        )
        db.commit()
        assert event.estimated_cost == Decimal("0.003600")
        assert event.cached_input_tokens == 400
        attempt = db.scalar(select(AIProviderAttempt).where(AIProviderAttempt.reservation_id == reservation.id))
        assert attempt is not None and attempt.provider_request_id == "provider-safe-id"


def test_household_generation_allowance_does_not_count_marking(client):
    parent, students = household(client, learners=1)
    parent_id, student_id = parent["user"]["id"], students[0]["id"]
    client.get("/parent/ai/settings", headers=headers(parent["access_token"]))
    with SessionLocal() as db:
        row = db.scalar(select(HouseholdAISetting).where(HouseholdAISetting.parent_id == parent_id))
        row.daily_generation_limit = 1
        db.commit()
    marking = reserve_ai_operation(
        operation_type="assessment_marking", request_reference="marking-not-generation",
        parent_id=parent_id, student_id=student_id,
    )
    generation = reserve_ai_operation(
        operation_type="academic_lesson_generation", request_reference="generation-after-marking",
        parent_id=parent_id, student_id=student_id,
    )
    assert marking.id != generation.id
    allowance = client.get("/parent/ai/settings", headers=headers(parent["access_token"]))
    assert allowance.status_code == 200
    usage = allowance.json()["learners"][0]["usage"]
    assert usage["total_used"] == 1
    assert usage["household_used"] == 1


def test_failure_releases_request_unit_but_unknown_provider_cost_stays_reserved(client):
    parent, students = household(client, learners=1)
    reservation = reserve_ai_operation(
        operation_type="academic_lesson_generation", request_reference="unknown-outcome",
        parent_id=parent["user"]["id"], student_id=students[0]["id"], question_count=5,
    )
    fail_ai_operation(reservation.id, provider_called=True)
    with SessionLocal() as db:
        row = db.get(AIUsageReservation, reservation.id)
        assert row.state == "uncertain"
        assert row.request_units == 0
        assert row.reserved_cost_usd is not None and row.reserved_cost_usd > 0


def test_parent_usage_is_household_scoped_and_unknown_cost_is_not_zero(client):
    parent, students = household(client, learners=1)
    other, _ = household(client, "Unrelated Parent", 1)
    with SessionLocal() as db:
        db.add_all([
            AIUsageEvent(operation_type="practice_question_generation", request_reference="own", parent_id=parent["user"]["id"], student_id=students[0]["id"], model="mock", prompt_version="v1", provider_status="success", provider_attempts=1),
            AIUsageEvent(operation_type="practice_question_generation", request_reference="other", parent_id=other["user"]["id"], model="mock", prompt_version="v1", provider_status="success", provider_attempts=1),
        ])
        db.commit()
    response = client.get("/parent/ai/usage?period=30d", headers=headers(parent["access_token"]))
    assert response.status_code == 200
    assert response.json()["requests"] == 1
    assert response.json()["estimated_cost_usd"] is None
    assert response.json()["cost_complete"] is False
