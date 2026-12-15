"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central environment-driven configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Mental Wellness Crisis Response SOP Pipeline"
    app_env: Literal["local", "test", "staging", "production"] = "local"
    debug: bool = False
    log_level: str = "INFO"

    # Database (PostgreSQL)
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop"
    )

    # Security & Authentication
    jwt_secret_key: str = Field(default="CHANGE_ME_LOCAL_DEV_ONLY", min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # AI Provider Selection (Mock mode is mandatory default)
    llm_provider: Literal["mock", "groq"] = "mock"
    groq_api_key: Optional[str] = None
    groq_model: str = "openai/gpt-oss-20b"
    groq_timeout_seconds: int = Field(default=30, ge=1, le=120)

    # RAG & Storage
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: str = "./data/storage"
    faiss_index_path: str = "./data/faiss_index"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    rag_embedding_dimension: int = Field(default=384, ge=16, le=4096)
    rag_chunk_size_chars: int = Field(default=800, ge=100, le=4000)
    rag_chunk_overlap_chars: int = Field(default=120, ge=0, le=1000)
    rag_similarity_threshold: float = Field(default=0.30, ge=-1.0, le=1.0)
    rag_top_k: int = Field(default=5, ge=1, le=50)
    rag_auto_sync_on_publish: bool = True

    # Configurable Open Governance Settings (OD-001, OD-002)
    jurisdiction: str = "UNSPECIFIED"
    organization_type: str = "UNSPECIFIED"

    # One-Time CLI Production User Bootstrap (never hardcoded; optional env vars only)
    bootstrap_secret: Optional[str] = None
    bootstrap_admin_password: Optional[str] = None
    bootstrap_operator_password: Optional[str] = None
    bootstrap_reviewer_password: Optional[str] = None
    bootstrap_auditor_password: Optional[str] = None

    @model_validator(mode="after")
    def _validate_non_local_security(self) -> "Settings":
        """Reject placeholder JWT secrets and wildcard CORS in staging/production."""
        if self.app_env in ("staging", "production"):
            if (
                self.jwt_secret_key == "CHANGE_ME_LOCAL_DEV_ONLY"
                or len(self.jwt_secret_key) < 32
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be replaced with a secret of at least 32 characters in staging/production."
                )
            if "*" in self.cors_origins:
                raise ValueError(
                    "Wildcard '*' CORS origins are forbidden when credentials are enabled in staging/production."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
