"""Application settings, loaded from environment variables and the root .env file."""
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

# backend/app/core/config.py -> parents[3] is the project root (where .env lives)
ROOT_DIR = Path(__file__).resolve().parents[3]


# Values copied unchanged from .env.example are not secrets.
PLACEHOLDER_PREFIXES = ("replace_with", "change_me", "changeme")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds values for other services
    )

    app_name: str = "OpportunityOS AI"
    app_env: str = "development"
    # Browser origins allowed to call the API (the Next.js dev server by default)
    cors_origins: list[str] = ["http://localhost:3000"]

    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr  # SecretStr hides the value in logs and error messages
    postgres_host: str = "localhost"
    postgres_port: int = 5433

    # ---- Authentication ----
    # REQUIRED: a long random secret used to sign login tokens. Generate one with:
    #   python -c "import secrets; print(secrets.token_urlsafe(48))"
    jwt_secret_key: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 8 * 60  # one working day
    auth_cookie_name: str = "oos_access"
    # True in production (HTTPS only). False locally because http://localhost is not HTTPS.
    auth_cookie_secure: bool = False

    # ---- AI: local embeddings (free, runs on CPU, no API key) ----
    # "fastembed": all-MiniLM-L6-v2 (ONNX, ~90 MB, downloaded once into models_cache/).
    # "hashing": tiny word-hashing fallback for offline use and tests (keyword-level, not semantic).
    embedding_provider: Literal["fastembed", "hashing"] = "fastembed"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_cache_dir: Path = ROOT_DIR / "models_cache"

    # ---- RAG assistant ----
    # Uploaded PDFs are stored here under random names (folder is in .gitignore).
    upload_dir: Path = ROOT_DIR / "uploads" / "documents"
    # "none" (default): extractive answers quoted from the documents, no LLM, always free and offline.
    # "ollama": a local LLM served by Ollama (free, optional). If it fails, the extractive answer is used.
    llm_provider: Literal["none", "ollama"] = "none"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:1.5b"

    # Local demo accounts created by the seed script (python -m app.seed).
    # Synthetic, local-only credentials; override them in .env if you like.
    demo_admin_email: str = "admin@example.com"
    demo_admin_password: SecretStr = SecretStr("AdminDemo#2026")
    demo_student_email: str = "student@example.com"
    demo_student_password: SecretStr = SecretStr("StudentDemo#2026")

    @model_validator(mode="after")
    def check_secrets(self) -> "Settings":
        """Refuse to start in production with an unsafe configuration; warn about it during development."""
        problems = []
        secret = self.jwt_secret_key.get_secret_value()
        if len(secret) < 32 or secret.startswith(PLACEHOLDER_PREFIXES):
            problems.append("JWT_SECRET_KEY must be a random value of at least 32 characters "
                            "(python -c \"import secrets; print(secrets.token_urlsafe(48))\")")
        if self.postgres_password.get_secret_value().startswith(PLACEHOLDER_PREFIXES):
            problems.append("POSTGRES_PASSWORD still has the example value from .env.example")
        if self.app_env == "production":
            if not self.auth_cookie_secure:
                problems.append("AUTH_COOKIE_SECURE must be true in production (cookies over HTTPS only)")
            if problems:
                raise ValueError("Unsafe production settings: " + "; ".join(problems))
        for problem in problems:
            warnings.warn(f"Development only: {problem}", stacklevel=2)
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def database_url(self) -> URL:
        """SQLAlchemy URL. URL.create() safely escapes special characters in the password."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
