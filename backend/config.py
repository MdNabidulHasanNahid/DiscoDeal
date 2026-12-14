"""Reads settings from the .env file. Every secret lives there, never in code."""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # the discount-website folder


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "discodeal"
    DATABASE_URL: str | None = None  # optional override (used by the automated tests)

    SECRET_KEY: str  # required: the app refuses to start without it
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    CORS_ORIGINS: str = "http://localhost:8000,http://127.0.0.1:8000"
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_MB: int = 2
    DEBUG: bool = False

    # Auto-fetch (scraper)
    SCRAPER_SCHEDULER: bool = True          # fetch shops automatically in the background
    SCRAPER_CHECK_MINUTES: int = 10         # how often the scheduler looks for shops that are due
    SCRAPER_ALLOW_LOCAL: bool = False       # allow localhost URLs (needed for the built-in demo shop)
    SCRAPER_USER_AGENT: str = "DiscoDealBot/1.0 (student project; deal aggregator)"

    @field_validator("SECRET_KEY")
    @classmethod
    def secret_must_be_strong(cls, v: str) -> str:
        if len(v) < 32 or v.startswith("replace-this"):
            raise ValueError("SECRET_KEY must be a random string of at least 32 characters (see .env.example)")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        return BASE_DIR / self.UPLOAD_DIR


@lru_cache
def get_settings() -> Settings:
    return Settings()
