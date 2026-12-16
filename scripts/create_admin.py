import argparse
import getpass
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select  # noqa: E402

from backend.app.database import SessionLocal, init_db  # noqa: E402
from backend.app.models import User  # noqa: E402
from backend.app.security import ADMIN_ROLE, hash_password  # noqa: E402
from backend.app.services.security_controls import record_security_event  # noqa: E402


def create_admin(full_name: str, email: str, password: str) -> User:
    init_db()
    normalized_email = email.strip().lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == normalized_email))
        if user:
            if user.role != ADMIN_ROLE:
                raise ValueError(
                    "The email already belongs to a non-admin account; automatic promotion is forbidden"
                )
            raise ValueError("An administrator with this email already exists")
        user = User(
            full_name=full_name.strip(),
            email=normalized_email,
            username=None,
            password_hash=hash_password(password),
            role=ADMIN_ROLE,
            is_active=True,
        )
        db.add(user)
        db.flush()
        record_security_event(
            db,
            "admin_provisioned",
            "success",
            actor_user_id=user.id,
            target_user_id=user.id,
            target_type="system_admin",
            metadata={"reason": "authorized_cli_bootstrap"},
        )
        db.commit()
        db.refresh(user)
        return user


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a Digital Kids Assistant system administrator."
    )
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument(
        "--confirm-create",
        action="store_true",
        help="Confirm this privileged account creation",
    )
    args = parser.parse_args()

    if not args.confirm_create:
        parser.error("--confirm-create is required")
    password = getpass.getpass("New administrator password: ")
    confirmation = getpass.getpass("Confirm administrator password: ")
    if password != confirmation:
        parser.error("Passwords do not match")
    if (
        len(password) < 12
        or not any(value.isalpha() for value in password)
        or not any(value.isdigit() for value in password)
    ):
        parser.error(
            "Password must contain at least 12 characters, including a letter and a number"
        )

    user = create_admin(args.full_name, args.email, password)
    print(
        f"Admin user ready: id={user.id}, email={user.email}, full_name={user.full_name}"
    )


if __name__ == "__main__":
    main()
