from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ApplyPilot"
    app_env: str = "development"
    debug: bool = False

    postgres_user: str = "applypilot"
    postgres_password: str = "applypilot_dev"
    postgres_db: str = "applypilot"
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    database_url: str = "postgresql+psycopg://applypilot:applypilot_dev@localhost:5433/applypilot"

    jwt_secret_key: str = "change-me-in-env-at-least-32-characters-long"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dim: int = 768

    upload_dir: str = str(ROOT_DIR / "backend" / "storage" / "resumes")
    max_resume_bytes: int = 5 * 1024 * 1024

    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "in"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if len(value.strip()) < 16:
            raise ValueError("JWT_SECRET_KEY must be at least 16 characters long")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
