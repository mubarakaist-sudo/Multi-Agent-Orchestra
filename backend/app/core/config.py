import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Determine backend base directory
BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    """Application runtime settings loaded from environment variables."""

    APP_ENV: str = "development"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    # MongoDB connection configuration
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DATABASE: str = "multi_agent_orchestra"
    MONGODB_TIMEOUT_MS: int = 10000

    # Model Provider Configuration (Gemini active in Milestone 1)
    DEFAULT_MODEL_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    MODEL_TIMEOUT_SECONDS: int = 30

    # Firebase Admin SDK
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""

    # Orchestration & Planning Bounds (Slice 1.3)
    PLANNER_MAX_OUTPUT_TOKENS: int = 512
    PLANNER_MAX_STEPS: int = 5
    VERIFICATION_RETRY_LIMIT: int = 1

    # Authentication & Session Security
    SESSION_COOKIE_NAME: str = "mao_session"
    SESSION_MAX_AGE_SECONDS: int = 60 * 60 * 24 * 7  # 7 days
    SESSION_COOKIE_SECURE: bool = False  # Set to True in production HTTPS
    SESSION_COOKIE_SAMESITE: str = "lax"
    VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 30
    RESET_TOKEN_EXPIRE_MINUTES: int = 30
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 5

    # Email Delivery (SMTP)
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = False
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 3
    SMTP_FROM_EMAIL: str = "noreply@multi-agent-orchestra.com"
    SMTP_FROM_NAME: str = "Multi-Agent Orchestra"
    RESEND_API_KEY: str = ""
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    BACKEND_BASE_URL: str = "http://127.0.0.1:8000"

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def model_timeout_ms(self) -> int:
        """SDK HTTP timeout in milliseconds."""
        return self.MODEL_TIMEOUT_SECONDS * 1000


settings = Settings()
