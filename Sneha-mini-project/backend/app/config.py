from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import AnyUrl, field_validator
from pydantic_settings import BaseSettings

# Load .env from backend/ directory (parent of app/)
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_ENV_FILE = _BACKEND_DIR / ".env"


class Settings(BaseSettings):
    app_name: str = "Food Delivery MVP"
    environment: str = "development"

    database_url: AnyUrl

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, v: object) -> object:
        if isinstance(v, str) and v.strip().upper().startswith("DATABASE_URL="):
            return v.split("=", 1)[1].strip().strip('"').strip("'")
        return v

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 1 day

    stripe_secret_key: str
    stripe_webhook_secret: Optional[str] = None

    frontend_url: AnyUrl = "http://localhost:5173"  # React dev default

    class Config:
        env_file = str(_ENV_FILE) if _ENV_FILE.exists() else ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()  # type: ignore[arg-type]

