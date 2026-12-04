"""Seed the disposable Playwright database; refuses every non-test environment."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import get_settings
from scripts.create_admin import create_admin


def main() -> None:
    settings = get_settings()
    if settings.app_env != "test":
        raise SystemExit("Refusing to seed an administrator outside APP_ENV=test")
    create_admin("Playwright Admin", "admin@playwright.test", "PlaywrightAdmin123!")


if __name__ == "__main__":
    main()
