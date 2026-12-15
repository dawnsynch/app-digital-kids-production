"""Seed the disposable Playwright database; refuses every non-test environment."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select

from backend.app.config import get_settings
from backend.app.database import SessionLocal, init_db
from backend.app.models import User
from backend.app.security import ADMIN_ROLE
from scripts.create_admin import create_admin


def main() -> None:
    settings = get_settings()
    if settings.app_env != "test":
        raise SystemExit("Refusing to seed an administrator outside APP_ENV=test")
    init_db()
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(func.lower(User.email) == "admin@playwright.test"))
        if existing:
            if existing.role != ADMIN_ROLE:
                raise SystemExit("Refusing to promote an existing non-admin test account")
            return
    create_admin("Playwright Admin", "admin@playwright.test", "PlaywrightAdmin123!")


if __name__ == "__main__":
    main()
