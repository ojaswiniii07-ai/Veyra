"""
Veyra Platform - Centralized Configuration Module
Loads settings securely from environment variables and .env file.
Passwords and secrets are never hardcoded in source code.
"""
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root if present
_BASE_DIR = Path(__file__).resolve().parent.parent
_ENV_PATH = _BASE_DIR / ".env"
_live_flag = os.getenv('VEYRA_LIVE_EXPLANATIONS')
if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH, override=False)
    _live_flag = os.getenv('VEYRA_LIVE_EXPLANATIONS')
else:
    # Preserve existing discovery for other settings; an ancestor's .env cannot opt this server in.
    load_dotenv()

class Settings:
    # Application Metadata
    APP_NAME: str = os.getenv("APP_NAME", "Veyra Orthopaedic Intelligence Platform")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    API_V1_PREFIX: str = os.getenv("API_V1_PREFIX", "/api/v1")
    AUTH_MODE: str = os.getenv('VEYRA_AUTH_MODE', 'disabled')
    BUNDLE_DIR: Path = Path(os.getenv('VEYRA_FROZEN_BUNDLE') or _BASE_DIR / 'weights' / 'frozen')
    # Off unless the shell or server-only root .env explicitly selects 1; never upload consent.
    LIVE_EXPLANATIONS: bool = _live_flag == '1'
    # No publicly known fallback signing secret. Deployments should configure a stable server secret.
    SECRET_KEY: str = os.getenv("SECRET_KEY") or secrets.token_urlsafe(40)

    # PostgreSQL Database Settings
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DB_USER: str = os.getenv("DB_USER", "postgres")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "postgres")
    DB_NAME: str = os.getenv("DB_NAME", "veyra")

    # Build or read DATABASE_URL
    @property
    def DATABASE_URL(self) -> str:
        env_url = os.getenv("DATABASE_URL")
        if env_url:
            return env_url
        return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    # SQLAlchemy 2.0 Pool Management
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "20"))
    DB_POOL_PRE_PING: bool = os.getenv("DB_POOL_PRE_PING", "true").lower() in ("true", "1", "yes")
    DB_POOL_RECYCLE: int = int(os.getenv("DB_POOL_RECYCLE", "3600"))

    # Private Object Storage
    STORAGE_PROVIDER: str = os.getenv("STORAGE_PROVIDER", "local")  # s3, gcs, minio, local
    STORAGE_ENDPOINT_URL: str | None = os.getenv("STORAGE_ENDPOINT_URL", None)
    STORAGE_BUCKET_CLINICAL: str = os.getenv("STORAGE_BUCKET_CLINICAL", "veyra-xrays-clinical")
    STORAGE_BUCKET_RESEARCH: str = os.getenv("STORAGE_BUCKET_RESEARCH", "veyra-xrays-research")
    STORAGE_BUCKET_REFERENCE: str = os.getenv("STORAGE_BUCKET_REFERENCE", "veyra-xrays-reference")
    STORAGE_REGION: str = os.getenv("STORAGE_REGION", "us-east-1")
    STORAGE_ACCESS_KEY: str = os.getenv("STORAGE_ACCESS_KEY", "")
    STORAGE_SECRET_KEY: str = os.getenv("STORAGE_SECRET_KEY", "")
    
    # Presigned URL TTL
    SIGNED_URL_EXPIRATION_SECONDS: int = int(os.getenv("SIGNED_URL_EXPIRATION_SECONDS", "900"))
    
    # Local Storage Directory
    LOCAL_STORAGE_DIR: str = os.getenv(
        "LOCAL_STORAGE_DIR", 
        str(_BASE_DIR / "storage_data")
    )

settings = Settings()
