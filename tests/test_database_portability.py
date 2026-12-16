from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.config import Settings
from scripts.postgres_migrate import _safe_source, _safe_target_url


def test_production_requires_explicit_postgresql():
    with pytest.raises(ValidationError, match="Production requires an explicit PostgreSQL"):
        Settings(
            app_env="production",
            database_url="sqlite:///unsafe-production.db",
            jwt_secret_key="production-test-secret",
            mock_ai_mode=True,
            frontend_base_url="https://kids.example.test",
            _env_file=None,
        )


def test_postgresql_url_is_normalized_to_psycopg():
    settings = Settings(
        app_env="test",
        database_url="postgresql://tester:secret@localhost/digital_kids_test_portability",
        jwt_secret_key="test-secret",
        mock_ai_mode=True,
        _env_file=None,
    )
    assert settings.database_url.startswith("postgresql+psycopg://")


def test_migration_tool_rejects_active_source():
    with pytest.raises(SystemExit, match="active SQLite"):
        _safe_source(Path("data/digital_kids_assistant.db"))


def test_migration_tool_rejects_non_disposable_target():
    with pytest.raises(SystemExit, match="database names must start"):
        _safe_target_url("postgresql+psycopg://tester:secret@localhost/digital_kids_production")
