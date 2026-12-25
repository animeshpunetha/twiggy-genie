"""Settings read from environment variables, or from .env in the repo root."""

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    gemini_api_key: str = ""  # without it, everything works except Genie
    gemini_model: str = "gemini-3.5-flash-lite"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Neon gives postgresql://..., but SQLAlchemy needs the driver name too."""
        return url.replace("postgresql://", "postgresql+psycopg://", 1)


settings = Settings()
