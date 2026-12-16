from decimal import Decimal
from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Digital Kids Assistant"
    app_env: str = "development"
    database_url: str = "sqlite:///./data/digital_kids_assistant.db"
    database_pool_size: int = Field(default=10, ge=1, le=100)
    database_max_overflow: int = Field(default=20, ge=0, le=200)
    database_pool_timeout_seconds: int = Field(default=15, ge=1, le=120)
    database_connect_timeout_seconds: int = Field(default=10, ge=1, le=60)
    database_statement_timeout_ms: int = Field(default=30000, ge=1000, le=300000)
    database_lock_timeout_ms: int = Field(default=5000, ge=100, le=60000)
    api_base_url: str = "http://localhost:8000"
    public_api_url: str = "http://localhost:8000"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    live_ai_processing_enabled: bool = False
    allowed_openai_models: str = "gpt-4.1-mini"
    mock_ai_mode: bool = Field(
        default=False,
        validation_alias=AliasChoices("MOCK_AI_MODE", "USE_MOCK_AI"),
    )
    allowed_origins: str = Field(
        default=(
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:8501,http://127.0.0.1:8501"
        ),
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "BACKEND_CORS_ORIGINS"),
    )
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    jwt_issuer: str = "digital-kids-learning-platform"
    password_reset_expire_minutes: int = 20
    frontend_base_url: str = "http://localhost:5173"
    security_email_delivery_mode: str = "disabled"
    guardian_consent_enforcement: bool = True
    privacy_notice_version: str = "2026-12-02"
    consent_statement_version: str = "2026-12-02"
    auth_rate_limit_window_seconds: int = 300
    auth_rate_limit_max_attempts: int = 8
    trusted_proxy_addresses: str = "127.0.0.1,::1"
    admin_access_enabled: bool = False
    admin_mfa_enforced: bool = False
    max_ai_requests_per_household_per_day: int = 250
    max_daily_provider_spend_usd: Decimal | None = None
    learner_session_expire_minutes: int = 30
    learner_handoff_expire_seconds: int = 180
    learner_pin_max_attempts: int = 5
    learner_pin_cooldown_seconds: int = 60
    tz: str = "Africa/Nairobi"
    max_questions_per_request: int = 10
    max_answer_length: int = 2000
    max_ai_requests_per_learner_per_hour: int = 50
    max_ai_requests_per_learner_per_day: int = 100
    max_marking_requests_per_parent_per_hour: int = 50
    assignment_publish_reservation_timeout_seconds: int = 300
    ai_usage_reservation_timeout_seconds: int = 300
    openai_timeout_seconds: int = 60
    openai_retry_count: int = 2
    generation_quality_retry_count: int = 1
    max_generation_response_bytes: int = 65536
    max_generated_question_length: int = 1000
    max_generated_answer_key_length: int = 2000
    max_generated_marking_guide_length: int = 2000
    max_generated_skill_length: int = 240
    openai_input_cost_per_million_usd: Decimal | None = None
    openai_cached_input_cost_per_million_usd: Decimal | None = None
    openai_output_cost_per_million_usd: Decimal | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("app_env")
    @classmethod
    def normalize_app_env(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"development", "staging", "production", "test"}:
            raise ValueError("APP_ENV must be one of: development, staging, production, test")
        return normalized

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, value: str | None, info):
        app_env = (info.data.get("app_env") or "development").lower()
        if app_env == "production" and not value:
            raise ValueError("JWT_SECRET_KEY is required in production")
        return value

    @model_validator(mode="after")
    def validate_production_requirements(self):
        database_scheme = self.database_url.split(":", 1)[0].lower()
        if database_scheme == "postgres":
            self.database_url = "postgresql+psycopg" + self.database_url[len("postgres"):]
            database_scheme = "postgresql+psycopg"
        elif database_scheme == "postgresql":
            self.database_url = "postgresql+psycopg" + self.database_url[len("postgresql"):]
            database_scheme = "postgresql+psycopg"
        if database_scheme not in {"sqlite", "postgresql+psycopg"}:
            raise ValueError("DATABASE_URL must use sqlite or postgresql+psycopg")
        if self.app_env == "production" and database_scheme != "postgresql+psycopg":
            raise ValueError("Production requires an explicit PostgreSQL DATABASE_URL")
        if self.app_env == "production" and not self.mock_ai_mode and not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when MOCK_AI_MODE is false in production")
        if self.app_env == "production" and not self.frontend_base_url.startswith("https://"):
            raise ValueError("FRONTEND_BASE_URL must use HTTPS in production")
        if self.app_env == "production" and not self.guardian_consent_enforcement:
            raise ValueError("GUARDIAN_CONSENT_ENFORCEMENT cannot be disabled in production")
        if self.security_email_delivery_mode not in {"disabled", "fake"}:
            raise ValueError("SECURITY_EMAIL_DELIVERY_MODE must be disabled or fake")
        if self.app_env == "production" and self.security_email_delivery_mode == "fake":
            raise ValueError("Fake security email delivery cannot be used in production")
        if self.app_env == "production" and self.admin_access_enabled and not self.admin_mfa_enforced:
            raise ValueError("ADMIN_ACCESS_ENABLED requires approved MFA in production")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
