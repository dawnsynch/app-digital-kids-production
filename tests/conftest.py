import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

# Configure an isolated database before pytest imports the application modules.
_test_data_dir = tempfile.TemporaryDirectory(prefix="digital-kids-pytest-")
_test_database_path = os.path.join(_test_data_dir.name, "test.db")
_requested_test_url = os.environ.get("TEST_DATABASE_URL")
if _requested_test_url:
    parsed_test_url = make_url(_requested_test_url)
    if not parsed_test_url.drivername.startswith("postgresql"):
        raise RuntimeError("TEST_DATABASE_URL must use PostgreSQL when explicitly provided")
    if parsed_test_url.host not in {"127.0.0.1", "localhost", "postgres"}:
        raise RuntimeError("PostgreSQL tests are restricted to an approved local host")
    if not (parsed_test_url.database or "").startswith("digital_kids_test_"):
        raise RuntimeError("PostgreSQL test database names must start with digital_kids_test_")
    _test_database_url = _requested_test_url
else:
    _test_database_url = f"sqlite:///{_test_database_path}"
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = _test_database_url
os.environ["JWT_SECRET_KEY"] = "pytest-only-secret-not-for-production"
os.environ["MOCK_AI_MODE"] = "true"
# An explicit empty override prevents pydantic-settings from reloading a local
# provider credential from .env. Automated tests must never make billable calls.
os.environ["OPENAI_API_KEY"] = ""
os.environ["LIVE_AI_PROCESSING_ENABLED"] = "false"
os.environ["GUARDIAN_CONSENT_ENFORCEMENT"] = "false"
os.environ["SECURITY_EMAIL_DELIVERY_MODE"] = "fake"
os.environ["AUTH_RATE_LIMIT_MAX_ATTEMPTS"] = "1000"
os.environ["ADMIN_ACCESS_ENABLED"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.database import Base, engine  # noqa: E402
from backend.app.main import app  # noqa: E402

_postgres_test = engine.dialect.name == "postgresql"
if _postgres_test:
    from alembic import command  # noqa: E402
    from alembic.config import Config  # noqa: E402

    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def isolated_database() -> Iterator[None]:
    engine.dispose()
    if _postgres_test:
        table_names = [table.name for table in reversed(Base.metadata.sorted_tables)]
        quoted = ", ".join(engine.dialect.identifier_preparer.quote(name) for name in table_names)
        with engine.begin() as connection:
            connection.exec_driver_sql(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE")
    else:
        for suffix in ("", "-wal", "-shm"):
            Path(f"{_test_database_path}{suffix}").unlink(missing_ok=True)
        Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client

