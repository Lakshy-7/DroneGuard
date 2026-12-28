"""Application configuration, read from environment variables / the project .env file."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent
DEV_SECRET = "dev-only-insecure-secret-change-me-0000000000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"), extra="ignore")

    APP_ENV: str = "development"  # development | production
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    SECRET_KEY: str = DEV_SECRET
    ENCRYPTION_KEY: str = ""  # base64 of 32 random bytes (AES-256)
    ACCESS_TOKEN_MINUTES: int = 60 * 24
    REFRESH_TOKEN_DAYS: int = 7
    DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'data' / 'droneguard.db').as_posix()}"
    REDIS_URL: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    TRUSTED_HOSTS: str = "*"
    RATE_LIMIT_PER_MINUTE: int = 600
    LOGIN_ATTEMPTS_PER_MINUTE: int = 10

    DATA_DIR: Path = ROOT_DIR / "data"
    MODELS_DIR: Path = BACKEND_DIR / "models_weights"
    PERSON_MODEL_PATH: str = "yolov8n.pt"
    WEAPON_MODEL_PATH: str = ""
    AI_DEVICE: str = "auto"  # auto | cpu | cuda
    MAX_UPLOAD_MB: int = 200

    ENABLE_REAL_DRONE_COMMANDS: bool = False
    SIMULATOR_ENABLED: bool = True

    FIREBASE_CREDENTIALS_FILE: str = ""
    SENTRY_DSN: str = ""

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def videos_dir(self) -> Path:
        return self.DATA_DIR / "sample_videos"

    @property
    def evidence_dir(self) -> Path:
        return self.DATA_DIR / "evidence"

    def validate_runtime(self) -> None:
        """Refuse to start a production server with development secrets."""
        if self.is_production:
            if self.DATABASE_URL.lower().startswith("sqlite"):
                raise RuntimeError("Set DATABASE_URL to the production database before running in production.")
            if self.SECRET_KEY == DEV_SECRET or len(self.SECRET_KEY) < 32 or "change-me" in self.SECRET_KEY:
                raise RuntimeError("Set a strong SECRET_KEY before running in production.")
            if not self.ENCRYPTION_KEY:
                raise RuntimeError("Set ENCRYPTION_KEY before running in production.")


settings = Settings()
