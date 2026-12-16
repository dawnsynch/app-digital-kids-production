from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import desc, select, text, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    AuthenticationRateLimit,
    GuardianConsent,
    LearnerHandoff,
    LearnerSession,
    PrivacyRequest,
    SecurityAuditEvent,
    Student,
    User,
)

ACADEMIC_PURPOSES = {"learner_profile", "academic_learning", "learning_history"}
AI_PURPOSE = "external_ai"
BIBLE_PURPOSE = "bible_learning"
SUPPORTED_CONSENT_PURPOSES = ACADEMIC_PURPOSES | {AI_PURPOSE, BIBLE_PURPOSE}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def record_security_event(
    db: Session,
    event_type: str,
    outcome: str,
    *,
    parent_id: int | None = None,
    student_id: int | None = None,
    actor_user_id: int | None = None,
    target_user_id: int | None = None,
    target_type: str | None = None,
    metadata: dict[str, str | int | bool | None] | None = None,
) -> None:
    safe_metadata = {key: value for key, value in (metadata or {}).items() if key in {
        "reason", "session_id", "request_type", "purpose", "status", "count", "scope",
        "setting_names", "previous_status", "new_status", "version", "permission",
        "previous_values", "new_values",
    }}
    db.add(SecurityAuditEvent(
        parent_id=parent_id,
        student_id=student_id,
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        target_type=target_type,
        event_type=event_type,
        outcome=outcome,
        metadata_json=json.dumps(safe_metadata, separators=(",", ":")) if safe_metadata else None,
    ))


def client_source(request: Request) -> str:
    # Deliberately ignore forwarded headers. Deployment must configure a trusted
    # proxy boundary before the application can safely consume them.
    return request.client.host if request.client else "unknown"


def _identity_hash(value: str) -> str:
    secret = get_settings().jwt_secret_key or "development-rate-limit-key"
    return hmac.new(secret.encode(), value.strip().lower().encode(), hashlib.sha256).hexdigest()


def enforce_rate_limit(
    db: Session,
    request: Request,
    scope: str,
    identity: str,
    *,
    include_source: bool = True,
) -> None:
    settings = get_settings()
    now = utc_now()
    window = timedelta(seconds=settings.auth_rate_limit_window_seconds)
    source = client_source(request) if include_source else "all-sources"
    key = _identity_hash(f"{scope}:{identity}:{source}")
    if db.bind and db.bind.dialect.name == "postgresql":
        # Transaction-scoped advisory locking makes the read/update bucket
        # operation consistent across API workers without holding a lock
        # beyond this short rate-limit transaction.
        lock_key = int.from_bytes(bytes.fromhex(key[:16]), "big", signed=True)
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
    bucket = db.scalar(
        select(AuthenticationRateLimit)
        .where(AuthenticationRateLimit.scope == scope, AuthenticationRateLimit.identity_hash == key)
        .order_by(desc(AuthenticationRateLimit.id))
        .limit(1)
    )
    if bucket and bucket.blocked_until and as_utc(bucket.blocked_until) > now:
        retry_after = max(1, int((as_utc(bucket.blocked_until) - now).total_seconds()))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )
    if not bucket or as_utc(bucket.window_started_at) + window <= now:
        bucket = AuthenticationRateLimit(scope=scope, identity_hash=key, window_started_at=now, attempts=0)
        db.add(bucket)
    bucket.attempts += 1
    if bucket.attempts > settings.auth_rate_limit_max_attempts:
        bucket.blocked_until = now + window
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again later.",
            headers={"Retry-After": str(settings.auth_rate_limit_window_seconds)},
        )
    db.commit()


def revoke_learner_sessions_for_parent(db: Session, parent_id: int, reason: str) -> int:
    now = utc_now()
    learner_ids = list(db.scalars(select(User.id).where(User.parent_id == parent_id, User.role == "learner")))
    if not learner_ids:
        return 0
    result = db.execute(
        update(LearnerSession)
        .where(LearnerSession.user_id.in_(learner_ids), LearnerSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.execute(
        update(LearnerHandoff)
        .where(LearnerHandoff.parent_id == parent_id, LearnerHandoff.used_at.is_(None), LearnerHandoff.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    record_security_event(db, "learner_sessions_revoked", "success", parent_id=parent_id, metadata={"reason": reason, "count": result.rowcount})
    return result.rowcount


def active_consent_purposes(db: Session, student_id: int) -> set[str]:
    latest: dict[str, GuardianConsent] = {}
    records = db.scalars(
        select(GuardianConsent)
        .where(GuardianConsent.student_id == student_id)
        .order_by(GuardianConsent.created_at, GuardianConsent.id)
    )
    for record in records:
        latest[record.purpose] = record
    settings = get_settings()
    return {
        purpose for purpose, record in latest.items()
        if record.action == "granted"
        and record.withdrawn_at is None
        and record.privacy_notice_version == settings.privacy_notice_version
        and record.consent_statement_version == settings.consent_statement_version
    }


def require_student_consent(db: Session, student_id: int, purposes: set[str]) -> None:
    settings = get_settings()
    if settings.app_env == "test" and not settings.guardian_consent_enforcement:
        return
    pending_deletion = db.scalar(
        select(PrivacyRequest.id).where(
            PrivacyRequest.student_id == student_id,
            PrivacyRequest.request_type == "learner_deletion",
            PrivacyRequest.status.in_(["pending", "restricted", "processing"]),
        )
    )
    active = active_consent_purposes(db, student_id)
    if pending_deletion or not purposes.issubset(active):
        student = db.get(Student, student_id)
        record_security_event(
            db,
            "learner_processing_blocked",
            "blocked",
            parent_id=student.parent_id if student else None,
            student_id=student_id,
            metadata={"reason": "privacy_restriction" if pending_deletion else "missing_consent"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Guardian authorization is required before this learning activity can continue.",
        )
