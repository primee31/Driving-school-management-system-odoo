from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
_DEV_DEFAULT_SECRET = "firstgear-dev-only-replace-with-strong-secret-key"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "FirstGear Driving School Management System"
    ENV: str = "development"
    SECRET_KEY: str = _DEV_DEFAULT_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    ALGORITHM: str = "HS256"

    # Primary Database URL:
    # - Supabase PostgreSQL (recommended for deployment):
    #   postgresql+psycopg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
    # - Local SQLite fallback (offline dev / pytest):
    #   sqlite:///./firstgear.db
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'firstgear.db').as_posix()}"

    # Optional server-side Supabase API credentials (NEVER expose service-role key to frontend!)
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "firstgear-private-docs"

    # Alembic is the single source of truth; set true only for quick ephemeral dev DBs
    AUTO_CREATE_SCHEMA: bool = False

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    AUTH_RATE_LIMIT_PER_MIN: int = 30

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def normalized_database_url(self) -> str:
        """Normalize postgres:// / postgresql:// URLs to SQLAlchemy psycopg3 & enforce SSL for Supabase."""
        raw = (self.DATABASE_URL or "").strip()
        if raw.startswith("postgres://"):
            raw = "postgresql+psycopg://" + raw[len("postgres://") :]
        elif raw.startswith("postgresql://") and "+psycopg" not in raw and "+psycopg2" not in raw:
            raw = "postgresql+psycopg://" + raw[len("postgresql://") :]

        if raw.startswith("postgresql+psycopg"):
            parsed = urlparse(raw)
            host = (parsed.hostname or "").lower()
            is_supabase = "supabase.co" in host or "supabase.com" in host
            if is_supabase:
                params = dict(parse_qsl(parsed.query, keep_blank_values=True))
                params.setdefault("sslmode", "require")
                raw = urlunparse(parsed._replace(query=urlencode(params)))
        return raw

    @property
    def is_sqlite(self) -> bool:
        return self.normalized_database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.normalized_database_url.startswith("postgresql")

    @property
    def is_supabase_pooler(self) -> bool:
        if not self.is_postgres:
            return False
        parsed = urlparse(self.normalized_database_url)
        host = (parsed.hostname or "").lower()
        return "pooler.supabase.com" in host or parsed.port == 6543

    @property
    def is_production(self) -> bool:
        return self.ENV.strip().lower() == "production"

    def validate_security(self) -> None:
        if self.is_production:
            if not self.SECRET_KEY or self.SECRET_KEY == _DEV_DEFAULT_SECRET or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "SECURITY ERROR: In ENV=production you must set a strong SECRET_KEY (>= 32 random chars) in .env."
                )
            if self.is_sqlite:
                raise ValueError(
                    "CONFIG ERROR: In ENV=production configure DATABASE_URL to Supabase PostgreSQL, not SQLite."
                )


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.validate_security()
    return s
