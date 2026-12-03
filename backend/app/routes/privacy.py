import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import (
    AssessmentAttempt,
    Assignment,
    GuardianConsent,
    GuardianVerification,
    LearnerSession,
    LearningInteraction,
    PrivacyRequest,
    SecurityAuditEvent,
    Student,
    User,
)
from ..schemas import (
    GuardianConsentRequest,
    GuardianConsentWithdrawalRequest,
    PrivacyRequestCreate,
    PrivacyRequestOut,
)
from ..security import require_parent, verify_password
from ..services.security_controls import (
    SUPPORTED_CONSENT_PURPOSES,
    active_consent_purposes,
    record_security_event,
    utc_now,
)

router = APIRouter(tags=["security and privacy"])


def _owned_student(db: Session, parent: User, student_id: int) -> Student:
    student = db.scalar(select(Student).where(Student.id == student_id, Student.parent_id == parent.id))
    if not student:
        raise HTTPException(status_code=404, detail="Learner not found")
    return student


def _require_password(parent: User, password: str) -> None:
    if not verify_password(password, parent.password_hash):
        raise HTTPException(status_code=403, detail="Unable to complete privacy request")


@router.get("/privacy/notice")
def privacy_notice():
    settings = get_settings()
    return {
        "privacy_notice_version": settings.privacy_notice_version,
        "consent_statement_version": settings.consent_statement_version,
        "title": "Child Privacy and Guardian Authorization",
        "summary": "Digital Kids uses a learner display name, grade and learning activity to provide lessons, assignments, feedback and progress history.",
        "ai_notice": "When live AI is enabled, required lesson topics, questions and learner answers may be processed by OpenAI. Parent names, emails and learner names are excluded from prompts by design.",
        "retention_notice": "Learning records are retained while the account is active. Final retention periods require operator and legal approval. Parents may request export, restriction and deletion review.",
        "verification_notice": "The current in-product check records account control and guardian self-attestation. It is not independent identity or guardianship verification.",
        "purposes": sorted(SUPPORTED_CONSENT_PURPOSES),
    }


@router.get("/parent/privacy/status")
def privacy_status(parent: User = Depends(require_parent), db: Session = Depends(get_db)):
    students = db.scalars(select(Student).where(Student.parent_id == parent.id).order_by(Student.id)).all()
    verification = db.scalar(select(GuardianVerification).where(GuardianVerification.parent_id == parent.id).order_by(desc(GuardianVerification.id)))
    return {
        "verification": None if not verification else {
            "status": verification.status,
            "method": verification.method,
            "assurance_level": verification.assurance_level,
            "independently_verified": verification.assurance_level == "independent",
        },
        "learners": [{
            "student_id": student.id,
            "name": student.name,
            "active_purposes": sorted(active_consent_purposes(db, student.id)),
        } for student in students],
        "privacy_notice_version": get_settings().privacy_notice_version,
        "consent_statement_version": get_settings().consent_statement_version,
    }


@router.post("/parent/privacy/consents", status_code=201)
def grant_consent(
    body: GuardianConsentRequest,
    parent: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    student = _owned_student(db, parent, body.student_id)
    _require_password(parent, body.parent_password)
    settings = get_settings()
    if body.privacy_notice_version != settings.privacy_notice_version or body.consent_statement_version != settings.consent_statement_version:
        raise HTTPException(status_code=409, detail="The privacy notice has changed. Review the latest version before consenting.")
    verification = GuardianVerification(
        parent_id=parent.id,
        method="account_password_reverification_and_guardian_declaration",
        status="self_attested",
        assurance_level="basic_account_control",
    )
    db.add(verification)
    db.flush()
    record_security_event(
        db,
        "guardian_verification_recorded",
        "success",
        parent_id=parent.id,
        student_id=student.id,
        metadata={"status": verification.status},
    )
    now = utc_now()
    for purpose in set(body.purposes):
        db.add(GuardianConsent(
            parent_id=parent.id,
            student_id=student.id,
            verification_id=verification.id,
            purpose=purpose,
            privacy_notice_version=settings.privacy_notice_version,
            consent_statement_version=settings.consent_statement_version,
            action="granted",
            created_at=now,
        ))
        record_security_event(db, "guardian_consent_granted", "success", parent_id=parent.id, student_id=student.id, metadata={"purpose": purpose})
    db.commit()
    return {"student_id": student.id, "active_purposes": sorted(active_consent_purposes(db, student.id)), "verification_status": "self_attested"}


@router.post("/parent/privacy/consents/withdraw")
def withdraw_consent(
    body: GuardianConsentWithdrawalRequest,
    parent: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    student = _owned_student(db, parent, body.student_id)
    _require_password(parent, body.parent_password)
    verification = db.scalar(select(GuardianVerification).where(GuardianVerification.parent_id == parent.id).order_by(desc(GuardianVerification.id)))
    if not verification:
        raise HTTPException(status_code=409, detail="No guardian authorization is recorded")
    now = utc_now()
    for purpose in set(body.purposes):
        db.add(GuardianConsent(
            parent_id=parent.id,
            student_id=student.id,
            verification_id=verification.id,
            purpose=purpose,
            privacy_notice_version=get_settings().privacy_notice_version,
            consent_statement_version=get_settings().consent_statement_version,
            action="withdrawn",
            created_at=now,
            withdrawn_at=now,
        ))
        record_security_event(db, "guardian_consent_withdrawn", "success", parent_id=parent.id, student_id=student.id, metadata={"purpose": purpose})
    learner_ids = select(User.id).where(User.student_id == student.id, User.role == "learner")
    db.execute(update(LearnerSession).where(LearnerSession.user_id.in_(learner_ids), LearnerSession.revoked_at.is_(None)).values(revoked_at=now))
    db.commit()
    return {"student_id": student.id, "active_purposes": sorted(active_consent_purposes(db, student.id))}


@router.post("/parent/privacy/requests", response_model=PrivacyRequestOut, status_code=201)
def create_privacy_request(
    body: PrivacyRequestCreate,
    parent: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    student = _owned_student(db, parent, body.student_id)
    _require_password(parent, body.parent_password)
    request = PrivacyRequest(
        parent_id=parent.id,
        student_id=student.id,
        request_type=body.request_type,
        status="completed" if body.request_type == "learner_export" else "restricted",
        restriction_reason=None if body.request_type == "learner_export" else "Deletion review is pending relational and legal-retention checks.",
        completed_at=utc_now() if body.request_type == "learner_export" else None,
    )
    db.add(request)
    db.flush()
    if body.request_type == "learner_deletion":
        learner_ids = select(User.id).where(User.student_id == student.id, User.role == "learner")
        db.execute(update(LearnerSession).where(LearnerSession.user_id.in_(learner_ids), LearnerSession.revoked_at.is_(None)).values(revoked_at=utc_now()))
    record_security_event(db, "privacy_request_created", "success", parent_id=parent.id, student_id=student.id, metadata={"request_type": body.request_type, "status": request.status})
    db.commit()
    db.refresh(request)
    return request


@router.get("/parent/privacy/requests", response_model=list[PrivacyRequestOut])
def list_privacy_requests(parent: User = Depends(require_parent), db: Session = Depends(get_db)):
    return db.scalars(select(PrivacyRequest).where(PrivacyRequest.parent_id == parent.id).order_by(desc(PrivacyRequest.id))).all()


@router.get("/parent/privacy/requests/{request_id}/export")
def export_learner_data(request_id: int, parent: User = Depends(require_parent), db: Session = Depends(get_db)):
    privacy_request = db.scalar(select(PrivacyRequest).where(PrivacyRequest.id == request_id, PrivacyRequest.parent_id == parent.id, PrivacyRequest.request_type == "learner_export"))
    if not privacy_request or privacy_request.status != "completed" or not privacy_request.student_id:
        raise HTTPException(status_code=404, detail="Export not found")
    student = _owned_student(db, parent, privacy_request.student_id)
    assessments = db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.student_id == student.id).order_by(AssessmentAttempt.id)).all()
    assignments = db.scalars(select(Assignment).where(Assignment.student_id == student.id, Assignment.parent_id == parent.id).order_by(Assignment.id)).all()
    interactions = db.scalars(select(LearningInteraction).where(LearningInteraction.student_id == student.id).order_by(LearningInteraction.id)).all()
    record_security_event(
        db,
        "privacy_export_completed",
        "success",
        parent_id=parent.id,
        student_id=student.id,
        metadata={"request_type": "learner_export", "status": "completed"},
    )
    db.commit()
    return {
        "export_version": "phase3d1-v1",
        "learner": {"id": student.id, "display_name": student.name, "grade": student.grade, "age_group": student.age_group, "created_at": student.created_at},
        "assessments": [{"id": item.id, "subject": item.subject, "topic": item.topic, "status": item.status, "student_answers": json.loads(item.student_answers_json) if item.student_answers_json else None, "result": json.loads(item.result_json) if item.result_json else None, "created_at": item.created_at} for item in assessments],
        "assignments": [{"id": item.id, "title": item.title, "subject": item.subject, "status": item.status, "due_at": item.due_at, "created_at": item.created_at} for item in assignments],
        "learning_history": [{"id": item.id, "module": item.module_name, "category": item.category, "topic": item.topic, "title": item.title, "status": item.status, "created_at": item.created_at} for item in interactions],
    }


@router.get("/parent/security/audit-events")
def security_audit_events(parent: User = Depends(require_parent), db: Session = Depends(get_db)):
    events = db.scalars(select(SecurityAuditEvent).where(SecurityAuditEvent.parent_id == parent.id).order_by(desc(SecurityAuditEvent.id)).limit(100)).all()
    return [{"id": item.id, "event_type": item.event_type, "outcome": item.outcome, "student_id": item.student_id, "metadata": json.loads(item.metadata_json) if item.metadata_json else None, "created_at": item.created_at} for item in events]
