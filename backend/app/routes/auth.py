import hashlib
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..database import get_db
from ..config import get_settings
from ..models import ParentSession, PasswordResetToken, User
from ..schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    GenericMessage,
    LoginRequest,
    ParentRegisterRequest,
    ParentSessionOut,
    ResetPasswordRequest,
    SessionRevokeRequest,
    TokenResponse,
    UserOut,
)
from ..security import (
    LEARNER_ROLE,
    PARENT_ROLE,
    ADMIN_ROLE,
    create_learner_access_token,
    create_parent_access_token,
    get_current_token_payload,
    get_current_user,
    hash_password,
    require_jwt_configured,
    require_parent,
    require_parent_or_admin,
    verify_password,
)
from ..services.security_controls import (
    as_utc,
    enforce_rate_limit,
    record_security_event,
    revoke_learner_sessions_for_parent,
    utc_now,
)
from ..services.security_email import send_password_reset

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _device_label(request: Request) -> str:
    return "Mobile browser" if "mobile" in request.headers.get("User-Agent", "").lower() else "Browser session"


def _issue_parent_session(db: Session, user: User, request: Request) -> str:
    access_token, _ = create_parent_access_token(db, user, _device_label(request))
    return access_token


@router.post("/register-parent", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_parent(payload: ParentRegisterRequest, request: Request, db: Session = Depends(get_db)):
    require_jwt_configured()
    email = payload.email.strip().lower()
    enforce_rate_limit(db, request, "parent_registration", email)
    existing = db.scalar(select(User).where(func.lower(User.email) == email))
    if existing:
        record_security_event(db, "parent_registration", "rejected", metadata={"reason": "unavailable_identity"})
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unable to create an account with those details")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        username=None,
        password_hash=hash_password(payload.password),
        role=PARENT_ROLE,
    )
    db.add(user)
    try:
        db.flush()
        access_token = _issue_parent_session(db, user, request)
        record_security_event(db, "parent_registration", "success", parent_id=user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unable to create an account with those details") from exc
    db.refresh(user)
    return {"access_token": access_token, "user": user}


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    require_jwt_configured()
    email = payload.email.strip().lower() if payload.email else None
    username = payload.username.strip().lower() if payload.username else None
    enforce_rate_limit(db, request, "account_login", email or username or "missing")
    if not email and not username:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email or username is required")

    conditions = []
    if email:
        conditions.append(func.lower(User.email) == email)
    if username:
        conditions.append(func.lower(User.username) == username)

    user = db.scalar(select(User).where(or_(*conditions)))
    if (
        not user
        or not user.is_active
        or (user.role == ADMIN_ROLE and not get_settings().admin_access_enabled)
        or not verify_password(payload.password, user.password_hash)
    ):
        record_security_event(
            db, "account_login", "failure",
            parent_id=user.id if user and user.role == PARENT_ROLE else None,
            actor_user_id=user.id if user and user.role == ADMIN_ROLE else None,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid login credentials")

    if user.role == LEARNER_ROLE:
        if not user.learner_access_enabled:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid login credentials")
        access_token, _ = create_learner_access_token(db, user)
        db.commit()
        return {"access_token": access_token, "user": user}
    access_token = _issue_parent_session(db, user, request)
    event_type = "admin_login" if user.role == ADMIN_ROLE else "parent_login"
    record_security_event(
        db, event_type, "success",
        parent_id=user.id if user.role == PARENT_ROLE else None,
        actor_user_id=user.id if user.role == ADMIN_ROLE else None,
        target_type="system_admin" if user.role == ADMIN_ROLE else None,
    )
    db.commit()
    return {"access_token": access_token, "user": user}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/logout", status_code=204)
def logout(
    payload: dict = Depends(get_current_token_payload),
    account: User = Depends(require_parent_or_admin),
    db: Session = Depends(get_db),
):
    session = db.scalar(select(ParentSession).where(ParentSession.session_id == payload.get("sid"), ParentSession.parent_id == account.id))
    if session and session.revoked_at is None:
        session.revoked_at = utc_now()
        session.revocation_reason = "account_logout"
    record_security_event(
        db, "admin_logout" if account.role == ADMIN_ROLE else "parent_logout", "success",
        parent_id=account.id if account.role == PARENT_ROLE else None,
        actor_user_id=account.id if account.role == ADMIN_ROLE else None,
    )
    db.commit()
    return Response(status_code=204)


@router.get("/sessions", response_model=list[ParentSessionOut])
def active_sessions(
    payload: dict = Depends(get_current_token_payload),
    account: User = Depends(require_parent_or_admin),
    db: Session = Depends(get_db),
):
    sessions = db.scalars(
        select(ParentSession)
        .where(ParentSession.parent_id == account.id, ParentSession.revoked_at.is_(None), ParentSession.expires_at > utc_now())
        .order_by(ParentSession.last_used_at.desc())
    ).all()
    return [ParentSessionOut(
        session_id=item.session_id,
        created_at=item.created_at,
        expires_at=item.expires_at,
        last_used_at=item.last_used_at,
        device_label=item.device_label,
        current=item.session_id == payload.get("sid"),
    ) for item in sessions]


@router.post("/sessions/{session_id}/revoke", status_code=204)
def revoke_session(
    session_id: str,
    body: SessionRevokeRequest,
    account: User = Depends(require_parent_or_admin),
    db: Session = Depends(get_db),
):
    if not verify_password(body.parent_password, account.password_hash):
        raise HTTPException(status_code=403, detail="Unable to revoke session")
    session = db.scalar(select(ParentSession).where(ParentSession.session_id == session_id, ParentSession.parent_id == account.id))
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.revoked_at is None:
        session.revoked_at = utc_now()
        session.revocation_reason = "parent_selected_revoke"
    record_security_event(
        db, "account_session_revoked", "success",
        parent_id=account.id if account.role == PARENT_ROLE else None,
        actor_user_id=account.id if account.role == ADMIN_ROLE else None,
        metadata={"session_id": session_id[:12]},
    )
    db.commit()
    return Response(status_code=204)


@router.post("/sessions/actions/revoke-all", status_code=204)
def revoke_all_sessions(
    body: SessionRevokeRequest,
    account: User = Depends(require_parent_or_admin),
    db: Session = Depends(get_db),
):
    if not verify_password(body.parent_password, account.password_hash):
        raise HTTPException(status_code=403, detail="Unable to revoke sessions")
    now = utc_now()
    result = db.execute(update(ParentSession).where(ParentSession.parent_id == account.id, ParentSession.revoked_at.is_(None)).values(revoked_at=now, revocation_reason="account_revoke_all"))
    if account.role == PARENT_ROLE:
        revoke_learner_sessions_for_parent(db, account.id, "parent_revoke_all")
    record_security_event(
        db, "account_sessions_revoked", "success",
        parent_id=account.id if account.role == PARENT_ROLE else None,
        actor_user_id=account.id if account.role == ADMIN_ROLE else None,
        metadata={"count": result.rowcount},
    )
    db.commit()
    return Response(status_code=204)


@router.post("/change-password", status_code=204)
def change_password(
    body: ChangePasswordRequest,
    parent: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    if not verify_password(body.current_password, parent.password_hash):
        raise HTTPException(status_code=403, detail="Unable to change password")
    parent.password_hash = hash_password(body.new_password)
    parent.credential_version += 1
    now = utc_now()
    db.execute(update(ParentSession).where(ParentSession.parent_id == parent.id, ParentSession.revoked_at.is_(None)).values(revoked_at=now, revocation_reason="password_changed"))
    revoke_learner_sessions_for_parent(db, parent.id, "password_changed")
    record_security_event(db, "parent_password_changed", "success", parent_id=parent.id)
    db.commit()
    return Response(status_code=204)


@router.post("/forgot-password", response_model=GenericMessage)
def forgot_password(body: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    enforce_rate_limit(db, request, "password_recovery_request", body.email)
    parent = db.scalar(select(User).where(func.lower(User.email) == body.email, User.role == PARENT_ROLE))
    if parent and parent.is_active:
        now = utc_now()
        db.execute(update(PasswordResetToken).where(PasswordResetToken.parent_id == parent.id, PasswordResetToken.used_at.is_(None), PasswordResetToken.revoked_at.is_(None)).values(revoked_at=now))
        raw_token = secrets.token_urlsafe(48)
        db.add(PasswordResetToken(parent_id=parent.id, token_hash=_token_hash(raw_token), expires_at=now + timedelta(minutes=get_settings().password_reset_expire_minutes)))
        reset_url = f"{get_settings().frontend_base_url.rstrip('/')}/parent/reset-password?token={raw_token}"
        delivered = send_password_reset(parent.email or "", reset_url)
        record_security_event(db, "password_reset_requested", "accepted", parent_id=parent.id, metadata={"status": "delivered" if delivered else "delivery_unavailable"})
        db.commit()
    return {"message": "If an eligible account exists, password reset instructions will be sent."}


@router.post("/reset-password", response_model=GenericMessage)
def reset_password(body: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    enforce_rate_limit(db, request, "password_recovery_complete", _token_hash(body.token))
    now = utc_now()
    reset = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == _token_hash(body.token)))
    if not reset or reset.used_at or reset.revoked_at or as_utc(reset.expires_at) <= now:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired")
    parent = db.get(User, reset.parent_id)
    if not parent or not parent.is_active or parent.role != PARENT_ROLE:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired")
    parent.password_hash = hash_password(body.new_password)
    parent.credential_version += 1
    reset.used_at = now
    db.execute(update(ParentSession).where(ParentSession.parent_id == parent.id, ParentSession.revoked_at.is_(None)).values(revoked_at=now, revocation_reason="password_reset"))
    db.execute(update(PasswordResetToken).where(PasswordResetToken.parent_id == parent.id, PasswordResetToken.id != reset.id, PasswordResetToken.used_at.is_(None), PasswordResetToken.revoked_at.is_(None)).values(revoked_at=now))
    revoke_learner_sessions_for_parent(db, parent.id, "password_reset")
    record_security_event(db, "password_reset_completed", "success", parent_id=parent.id)
    db.commit()
    return {"message": "Your password has been reset. Sign in with the new password."}
