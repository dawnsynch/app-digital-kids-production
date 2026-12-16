from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.database import SessionLocal
from backend.app.models import Assignment, AssignmentAuditEvent, AssessmentAttempt


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _family(client: TestClient, label: str = "Assignment", grade: int = 5) -> tuple[dict, dict, dict]:
    parent = client.post(
        "/auth/register-parent",
        json={"full_name": f"{label} Parent", "email": f"{uuid4().hex}@example.com", "password": "password123"},
    ).json()
    student = client.post(
        "/students",
        json={"name": f"{label} Learner", "grade": grade},
        headers=_headers(parent["access_token"]),
    ).json()
    assert client.post(
        f"/students/{student['id']}/learner-pin",
        json={"parent_password": "password123", "pin": "246810"},
        headers=_headers(parent["access_token"]),
    ).status_code == 200
    handoff = client.post(
        f"/students/{student['id']}/learner-handoff", headers=_headers(parent["access_token"])
    ).json()
    learner = client.post(
        "/auth/learner/redeem", json={"challenge": handoff["challenge"], "pin": "246810"}
    ).json()
    return parent, student, learner


def _draft_payload(student_id: int, request_id: str | None = None, **overrides) -> dict:
    payload = {
        "request_id": request_id or f"create_{uuid4().hex}",
        "student_id": student_id,
        "term": 1,
        "subject": "Mathematics",
        "strand": "Fractions",
        "difficulty": "Medium",
        "question_count": 5,
        "title": "Fractions practice",
        "instructions": "Show your working clearly.",
    }
    payload.update(overrides)
    return payload


def _create_draft(client: TestClient, parent: dict, student: dict, **overrides) -> dict:
    response = client.post(
        "/parent/assignments",
        json=_draft_payload(student["id"], **overrides),
        headers=_headers(parent["access_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _publish(client: TestClient, parent: dict, draft: dict, request_id: str | None = None):
    return client.post(
        f"/parent/assignments/{draft['id']}/publish",
        json={"request_id": request_id or f"publish_{uuid4().hex}", "expected_version": draft["version"]},
        headers=_headers(parent["access_token"]),
    )


def test_parent_assignment_create_replay_list_edit_and_ownership(client: TestClient):
    parent_a, student_a, learner_a = _family(client, "Owner")
    parent_b, student_b, _ = _family(client, "Other")
    headers_a = _headers(parent_a["access_token"])
    request_id = f"create_{uuid4().hex}"
    payload = _draft_payload(student_a["id"], request_id)

    options = client.get(f"/parent/assignments/options?student_id={student_a['id']}", headers=headers_a)
    assert options.status_code == 200
    assert options.headers["cache-control"] == "no-store"
    assert options.json()["grade"] == 5
    mathematics = next(item for item in options.json()["subjects"] if item["name"] == "Mathematics")
    assert mathematics["id"] == "mathematics"
    assert mathematics["verification_status"] == "source_verified"
    assert "Numbers" in mathematics["strands"]
    assert "Fractions" not in mathematics["strands"]

    first = client.post("/parent/assignments", json=payload, headers=headers_a)
    replay = client.post("/parent/assignments", json=payload, headers=headers_a)
    assert first.status_code == replay.status_code == 201
    assert first.json()["id"] == replay.json()["id"]
    assert first.json()["status"] == "draft"
    assert first.json()["version"] == 1
    assert first.json()["allowed_actions"] == ["edit", "publish", "cancel"]
    conflict = client.post("/parent/assignments", json={**payload, "title": "Different"}, headers=headers_a)
    assert conflict.status_code == 409

    listed = client.get("/parent/assignments?status=draft&limit=1", headers=headers_a)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [first.json()["id"]]
    edited = client.patch(
        f"/parent/assignments/{first.json()['id']}",
        json={"expected_version": 1, "title": "Updated fractions", "instructions": None},
        headers=headers_a,
    )
    assert edited.status_code == 200
    assert edited.json()["version"] == 2
    assert edited.json()["instructions"] is None
    assert client.patch(
        f"/parent/assignments/{first.json()['id']}",
        json={"expected_version": 1, "title": "Stale overwrite"},
        headers=headers_a,
    ).status_code == 409

    assert client.get(
        f"/parent/assignments/{first.json()['id']}", headers=_headers(parent_b["access_token"])
    ).status_code == 404
    assert client.post(
        "/parent/assignments",
        json=_draft_payload(student_b["id"]),
        headers=headers_a,
    ).status_code == 404
    assert client.post(
        "/parent/assignments", json=_draft_payload(student_a["id"]), headers=_headers(learner_a["access_token"])
    ).status_code == 403
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Assignment.id))) == 1
        events = db.scalars(select(AssignmentAuditEvent).order_by(AssignmentAuditEvent.id)).all()
        assert [event.event_type for event in events] == ["assignment_created", "assignment_edited"]


def test_publish_is_idempotent_links_one_safe_assessment_and_cancellation_blocks_direct_access(client: TestClient):
    parent, student, learner = _family(client, "Publish")
    draft = _create_draft(client, parent, student)
    request_id = f"publish_{uuid4().hex}"
    published = _publish(client, parent, draft, request_id)
    assert published.status_code == 200, published.text
    body = published.json()
    assert body["status"] == "assigned"
    assert body["assessment_id"]
    assert body["linked_assessment"]["status"] == "ready"
    replay = client.post(
        f"/parent/assignments/{draft['id']}/publish",
        json={"request_id": request_id, "expected_version": draft["version"]},
        headers=_headers(parent["access_token"]),
    )
    assert replay.status_code == 200
    assert replay.json()["assessment_id"] == body["assessment_id"]

    safe = client.get(f"/revision/learner/{body['assessment_id']}", headers=_headers(learner["access_token"]))
    assert safe.status_code == 200
    assert "expected_answer" not in safe.text
    assert "marking_guide" not in safe.text
    cancelled = client.post(
        f"/parent/assignments/{draft['id']}/cancel",
        json={"request_id": f"cancel_{uuid4().hex}", "expected_version": body["version"], "reason": "Plans changed"},
        headers=_headers(parent["access_token"]),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get(
        f"/revision/learner/{body['assessment_id']}", headers=_headers(learner["access_token"])
    ).status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 1
        assignment = db.get(Assignment, draft["id"])
        assert assignment is not None and assignment.assessment_id == body["assessment_id"]
        assert db.get(AssessmentAttempt, body["assessment_id"]) is not None


def test_published_assignment_can_edit_safe_fields_without_losing_publish_idempotency(client: TestClient):
    parent, student, _ = _family(client, "Published Edit")
    draft = _create_draft(client, parent, student)
    publish_request_id = f"publish_{uuid4().hex}"
    published = _publish(client, parent, draft, publish_request_id).json()
    due_utc = datetime.now(timezone.utc) + timedelta(days=3)

    edited = client.patch(
        f"/parent/assignments/{draft['id']}",
        json={
            "expected_version": published["version"],
            "title": "Updated published title",
            "instructions": "Complete every question.",
            "due_local": due_utc.replace(tzinfo=None).isoformat(timespec="minutes"),
            "due_timezone": "UTC",
        },
        headers=_headers(parent["access_token"]),
    )
    assert edited.status_code == 200, edited.text
    body = edited.json()
    assert body["status"] == "assigned"
    assert body["version"] == published["version"] + 1
    assert body["assessment_id"] == published["assessment_id"]
    assert client.patch(
        f"/parent/assignments/{draft['id']}",
        json={"expected_version": body["version"], "question_count": 10},
        headers=_headers(parent["access_token"]),
    ).status_code == 409
    assert client.patch(
        f"/parent/assignments/{draft['id']}",
        json={"expected_version": published["version"], "title": "Stale edit"},
        headers=_headers(parent["access_token"]),
    ).status_code == 409
    replay = client.post(
        f"/parent/assignments/{draft['id']}/publish",
        json={"request_id": publish_request_id, "expected_version": draft["version"]},
        headers=_headers(parent["access_token"]),
    )
    assert replay.status_code == 200
    assert replay.json()["assessment_id"] == published["assessment_id"]
    with SessionLocal() as db:
        assignment = db.get(Assignment, draft["id"])
        assert assignment is not None and assignment.publish_request_id == publish_request_id
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 1
        events = db.scalars(
            select(AssignmentAuditEvent)
            .where(AssignmentAuditEvent.assignment_id == draft["id"])
            .order_by(AssignmentAuditEvent.id)
        ).all()
        assert [event.event_type for event in events] == [
            "assignment_created", "assignment_publish_requested", "assignment_published", "assignment_edited",
        ]


def test_linked_submission_rejects_cancel_and_release_completes_assignment(client: TestClient):
    parent, student, learner = _family(client, "Lifecycle")
    draft = _create_draft(client, parent, student)
    published = _publish(client, parent, draft).json()
    assessment = client.get(
        f"/revision/learner/{published['assessment_id']}", headers=_headers(learner["access_token"])
    ).json()
    answers = [{"question_id": item["id"], "answer": f"answer {item['id']}"} for item in assessment["questions"]]
    submitted = client.post(
        f"/revision/learner/{published['assessment_id']}/submit",
        json={"request_id": f"submit_{uuid4().hex}", "answers": answers},
        headers=_headers(learner["access_token"]),
    )
    assert submitted.status_code == 200
    detail = client.get(
        f"/parent/assignments/{draft['id']}", headers=_headers(parent["access_token"])
    ).json()
    assert detail["status"] == "submitted"
    assert client.post(
        f"/parent/assignments/{draft['id']}/cancel",
        json={"request_id": f"cancel_{uuid4().hex}", "expected_version": detail["version"]},
        headers=_headers(parent["access_token"]),
    ).status_code == 409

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
    completed = client.get(f"/parent/assignments/{draft['id']}", headers=parent_headers).json()
    assert completed["status"] == "completed"
    assert completed["completed_at"] is not None
    with SessionLocal() as db:
        events = db.scalars(
            select(AssignmentAuditEvent).where(AssignmentAuditEvent.assignment_id == draft["id"]).order_by(AssignmentAuditEvent.id)
        ).all()
        assert [event.event_type for event in events] == [
            "assignment_created", "assignment_publish_requested", "assignment_published",
            "assignment_submitted", "assignment_completed",
        ]
        assert all("token" not in (event.metadata_json or "").lower() for event in events)


def test_due_dates_validation_overdue_and_generation_failure_recovery(client: TestClient, monkeypatch):
    parent, student, _ = _family(client, "Deadline")
    headers = _headers(parent["access_token"])
    future_utc = datetime.now(timezone.utc) + timedelta(days=2)
    future_nairobi = future_utc.astimezone(ZoneInfo("Africa/Nairobi"))
    due_local = future_nairobi.replace(tzinfo=None).isoformat(timespec="minutes")
    draft = _create_draft(
        client, parent, student, due_local=due_local, due_timezone="Africa/Nairobi"
    )
    assert datetime.fromisoformat(draft["due_at"]).utcoffset() == timedelta(0)
    invalid_zone = client.post(
        "/parent/assignments",
        json=_draft_payload(student["id"], due_local=due_local, due_timezone="Mars/Olympus"),
        headers=headers,
    )
    assert invalid_zone.status_code == 400
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).replace(tzinfo=None).isoformat(timespec="minutes")
    assert client.post(
        "/parent/assignments",
        json=_draft_payload(student["id"], due_local=past, due_timezone="UTC"), headers=headers,
    ).status_code == 400

    monkeypatch.setattr(
        "backend.app.routes.assignments.generate_validated_questions",
        lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("provider secret")),
    )
    failed = _publish(client, parent, draft, f"publish_{uuid4().hex}")
    assert failed.status_code == 503
    assert "provider secret" not in failed.text
    current = client.get(f"/parent/assignments/{draft['id']}", headers=headers).json()
    assert current["status"] == "draft" and current["assessment_id"] is None

    from backend.app.services.fallback_service import mock_revision_questions
    monkeypatch.setattr(
        "backend.app.routes.assignments.generate_validated_questions",
        lambda **kwargs: mock_revision_questions(
            kwargs["grade"], kwargs["term"], kwargs["subject"], kwargs["strand"], kwargs["difficulty"], kwargs["count"]
        )["questions"],
    )
    recovered = _publish(client, parent, current, f"publish_{uuid4().hex}")
    assert recovered.status_code == 200
    with SessionLocal() as db:
        assignment = db.get(Assignment, draft["id"])
        assert assignment is not None
        assignment.due_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    overdue = client.get(f"/parent/assignments/{draft['id']}", headers=headers).json()
    assert overdue["is_overdue"] is True
    assert overdue["is_late_submission"] is False


def test_timezone_validation_and_exact_utc_conversion(client: TestClient):
    parent, student, _ = _family(client, "Timezone")
    headers = _headers(parent["access_token"])
    local_due = (datetime.now(ZoneInfo("Africa/Nairobi")) + timedelta(days=4)).replace(second=0, microsecond=0)
    created = _create_draft(
        client,
        parent,
        student,
        due_local=local_due.replace(tzinfo=None).isoformat(timespec="minutes"),
        due_timezone="Africa/Nairobi",
    )
    assert datetime.fromisoformat(created["due_at"]) == local_due.astimezone(timezone.utc)
    for local_value in ("2030-03-10T02:30", "2030-11-03T01:30"):
        response = client.post(
            "/parent/assignments",
            json=_draft_payload(
                student["id"], due_local=local_value, due_timezone="America/New_York"
            ),
            headers=headers,
        )
        assert response.status_code == 400


def test_assignment_security_ownership_and_schema_boundaries(client: TestClient):
    parent_a, student_a, learner_a = _family(client, "Boundary Owner")
    parent_b, student_b, _ = _family(client, "Boundary Other")
    draft = _create_draft(client, parent_a, student_a)
    headers_b = _headers(parent_b["access_token"])
    assignment_path = f"/parent/assignments/{draft['id']}"

    assert client.get(f"/parent/assignments/options?student_id={student_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/parent/assignments?student_id={student_a['id']}", headers=headers_b).status_code == 404
    assert client.get(assignment_path, headers=headers_b).status_code == 404
    assert client.patch(
        assignment_path,
        json={"expected_version": draft["version"], "title": "Unauthorized"},
        headers=headers_b,
    ).status_code == 404
    assert client.post(
        f"{assignment_path}/publish",
        json={"request_id": f"publish_{uuid4().hex}", "expected_version": draft["version"]},
        headers=headers_b,
    ).status_code == 404
    assert client.post(
        f"{assignment_path}/cancel",
        json={"request_id": f"cancel_{uuid4().hex}", "expected_version": draft["version"]},
        headers=headers_b,
    ).status_code == 404
    assert client.get("/parent/assignments", headers=_headers(learner_a["access_token"])).status_code == 403
    forged = _draft_payload(student_b["id"])
    forged["parent_id"] = parent_a["user"]["id"]
    assert client.post("/parent/assignments", json=forged, headers=headers_b).status_code == 422


def test_assignment_cursor_pagination_is_stable_and_parent_scoped(client: TestClient):
    parent, student, _ = _family(client, "Pagination")
    other_parent, other_student, _ = _family(client, "Pagination Other")
    created = [_create_draft(client, parent, student, title=f"Page item {index}") for index in range(4)]
    _create_draft(client, other_parent, other_student, title="Invisible item")
    headers = _headers(parent["access_token"])

    first = client.get("/parent/assignments?limit=2", headers=headers)
    assert first.status_code == 200
    first_body = first.json()
    assert len(first_body["items"]) == 2 and first_body["next_cursor"]
    second = client.get(
        "/parent/assignments",
        params={"limit": 2, "cursor": first_body["next_cursor"]},
        headers=headers,
    )
    assert second.status_code == 200
    ids = [item["id"] for item in first_body["items"] + second.json()["items"]]
    assert len(ids) == len(set(ids)) == 4
    assert set(ids) == {item["id"] for item in created}
    assert second.json()["next_cursor"] is None
    assert client.get("/parent/assignments?cursor=not-a-cursor", headers=headers).status_code == 422


def test_failed_publish_key_is_not_retried_and_new_key_recovers_once(client: TestClient, monkeypatch):
    parent, student, _ = _family(client, "Retry")
    draft = _create_draft(client, parent, student)
    failed_key = f"publish_{uuid4().hex}"
    calls = 0

    def fail_generation(**_kwargs):
        nonlocal calls
        calls += 1
        raise RuntimeError("private provider failure")

    monkeypatch.setattr("backend.app.routes.assignments.generate_validated_questions", fail_generation)
    assert _publish(client, parent, draft, failed_key).status_code == 503
    assert _publish(client, parent, draft, failed_key).status_code == 503
    assert calls == 1

    from backend.app.services.fallback_service import mock_revision_questions

    def recover_generation(**kwargs):
        nonlocal calls
        calls += 1
        return mock_revision_questions(
            kwargs["grade"], kwargs["term"], kwargs["subject"], kwargs["strand"], kwargs["difficulty"], kwargs["count"]
        )["questions"]

    monkeypatch.setattr("backend.app.routes.assignments.generate_validated_questions", recover_generation)
    current = client.get(
        f"/parent/assignments/{draft['id']}", headers=_headers(parent["access_token"])
    ).json()
    assert _publish(client, parent, current, f"publish_{uuid4().hex}").status_code == 200
    assert calls == 2
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 1
        events = db.scalars(
            select(AssignmentAuditEvent)
            .where(AssignmentAuditEvent.assignment_id == draft["id"])
            .order_by(AssignmentAuditEvent.id)
        ).all()
        assert [event.event_type for event in events] == [
            "assignment_created", "assignment_publish_requested", "assignment_publish_failed",
            "assignment_publish_recovered", "assignment_publish_requested", "assignment_published",
        ]


def test_simultaneous_publish_reserves_single_generation(client: TestClient, monkeypatch):
    parent, student, _ = _family(client, "Concurrent")
    draft = _create_draft(client, parent, student)
    calls = 0

    from backend.app.services.fallback_service import mock_revision_questions

    def generate(**kwargs):
        nonlocal calls
        calls += 1
        return mock_revision_questions(
            kwargs["grade"], kwargs["term"], kwargs["subject"], kwargs["strand"], kwargs["difficulty"], kwargs["count"]
        )["questions"]

    monkeypatch.setattr("backend.app.routes.assignments.generate_validated_questions", generate)
    request_id = f"publish_{uuid4().hex}"

    def call_publish():
        return _publish(client, parent, draft, request_id)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = [future.result() for future in [pool.submit(call_publish), pool.submit(call_publish)]]
    assert sorted(response.status_code for response in responses) in ([200, 200], [200, 409])
    with SessionLocal() as db:
        assignment = db.get(Assignment, draft["id"])
        assert assignment is not None and assignment.status == "assigned"
        assert db.scalar(select(func.count(AssessmentAttempt.id))) == 1
    assert calls == 1


def test_simultaneous_edits_with_same_version_have_one_winner(client: TestClient):
    parent, student, _ = _family(client, "Concurrent Edit")
    draft = _create_draft(client, parent, student)

    def edit(title: str):
        return client.patch(
            f"/parent/assignments/{draft['id']}",
            json={"expected_version": draft["version"], "title": title},
            headers=_headers(parent["access_token"]),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = [future.result() for future in [pool.submit(edit, "First edit"), pool.submit(edit, "Second edit")]]
    assert sorted(response.status_code for response in responses) == [200, 409]
    with SessionLocal() as db:
        assignment = db.get(Assignment, draft["id"])
        assert assignment is not None and assignment.version == draft["version"] + 1
        assert db.scalar(
            select(func.count(AssignmentAuditEvent.id)).where(
                AssignmentAuditEvent.assignment_id == draft["id"],
                AssignmentAuditEvent.event_type == "assignment_edited",
            )
        ) == 1


def test_simultaneous_cancel_and_submit_has_one_consistent_winner(client: TestClient):
    parent, student, learner = _family(client, "Race")
    draft = _create_draft(client, parent, student)
    published = _publish(client, parent, draft).json()
    assessment = client.get(
        f"/revision/learner/{published['assessment_id']}", headers=_headers(learner["access_token"])
    ).json()
    answers = [{"question_id": item["id"], "answer": "a complete race-safe answer"} for item in assessment["questions"]]

    def submit():
        return client.post(
            f"/revision/learner/{published['assessment_id']}/submit",
            json={"request_id": f"submit_{uuid4().hex}", "answers": answers},
            headers=_headers(learner["access_token"]),
        )

    def cancel():
        return client.post(
            f"/parent/assignments/{draft['id']}/cancel",
            json={"request_id": f"cancel_{uuid4().hex}", "expected_version": published["version"]},
            headers=_headers(parent["access_token"]),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        submit_future = pool.submit(submit)
        cancel_future = pool.submit(cancel)
        submit_response, cancel_response = submit_future.result(), cancel_future.result()
    assert sorted([submit_response.status_code, cancel_response.status_code]) == [200, 409]
    with SessionLocal() as db:
        assignment = db.get(Assignment, draft["id"])
        attempt = db.get(AssessmentAttempt, published["assessment_id"])
        assert assignment is not None and attempt is not None
        if assignment.status == "cancelled":
            assert attempt.status == "ready"
            assert attempt.student_answers_json is None
        else:
            assert assignment.status == "submitted"
            assert attempt.status == "submitted"
