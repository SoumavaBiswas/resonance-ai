"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the AI Feedback Voice Agent platform."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AI Feedback Agent"
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://localhost:3000",
            "http://localhost:8080",
        ]
    )

    # Security & Auth
    jwt_secret_key: str = "change-me-in-production-use-64-char-random-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    allow_demo_auth: bool = True
    demo_admin_email: str = "admin@feedbackai.local"
    demo_admin_password: str = "DemoAdmin123!"
    rate_limit_requests_per_minute: int = 120

    # Database
    database_url: str = (
        "postgresql+asyncpg://feedback_user:feedback_pass@localhost:5432/feedback_ai"
    )
    sync_database_url: str = (
        "postgresql+psycopg://feedback_user:feedback_pass@localhost:5432/feedback_ai"
    )

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Integration Mode Toggles
    demo_mode: bool = True
    telephony_provider: Literal["mock", "exotel"] = "mock"
    whatsapp_provider: Literal["mock", "gupshup"] = "mock"
    stt_provider: Literal["mock", "whisper"] = "mock"
    tts_provider: Literal["mock", "openai"] = "mock"

    # LLM Provider Settings
    llm_provider: Literal["openai", "gemini", "mistral", "mock"] = "mock"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    mistral_api_key: str = ""
    mistral_model: str = "mistral-small-latest"
    llm_temperature: float = 0.4
    llm_max_tokens: int = 1024
    llm_timeout_seconds: int = 30

    # Speech Settings
    whisper_model: str = "whisper-1"
    openai_tts_model: str = "tts-1"
    openai_tts_voice: str = "nova"
    speech_timeout_seconds: int = 30

    # Exotel Settings
    exotel_account_sid: str = ""
    exotel_api_key: str = ""
    exotel_api_token: str = ""
    exotel_subdomain: str = "api.in.exotel.com"
    exotel_caller_id: str = ""
    exotel_app_id: str = ""
    exotel_webhook_secret: str = ""
    public_base_url: str = "http://localhost:8000"
    public_ws_url: str = "ws://localhost:8000"

    # Gupshup Settings
    gupshup_api_key: str = ""
    gupshup_app_name: str = ""
    gupshup_source_number: str = ""
    gupshup_template_id: str = ""
    gupshup_webhook_secret: str = ""

    # Business Rules & Privacy
    review_eligibility_min_score: int = 4
    default_review_url: str = "https://g.page/r/example-hotel/review"
    whatsapp_cooldown_hours: int = 24
    recording_retention_days: int = 30
    max_call_retries: int = 3
    call_retry_base_delay_seconds: int = 30

    @computed_field
    @property
    def is_openai_configured(self) -> bool:
        return bool(self.openai_api_key.strip())

    @computed_field
    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @computed_field
    @property
    def is_mistral_configured(self) -> bool:
        return bool(self.mistral_api_key.strip())

    @computed_field
    @property
    def is_exotel_configured(self) -> bool:
        return bool(
            self.exotel_account_sid.strip()
            and self.exotel_api_key.strip()
            and self.exotel_api_token.strip()
            and self.exotel_caller_id.strip()
        )

    @computed_field
    @property
    def is_gupshup_configured(self) -> bool:
        return bool(
            self.gupshup_api_key.strip()
            and self.gupshup_app_name.strip()
            and self.gupshup_source_number.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
