"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def _build_database_url() -> str:
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return explicit_url

    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER", "root")
    password = os.getenv("MYSQL_PASSWORD", "")
    database = os.getenv("MYSQL_DATABASE", "proctored_assessment")

    encoded_user = quote_plus(user)
    encoded_password = quote_plus(password)
    return f"mysql+pymysql://{encoded_user}:{encoded_password}@{host}:{port}/{database}"


class Settings:
    """Runtime settings for the Proctored Assessment backend."""

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "Proctored Assessment API")
        self.database_url: str = _build_database_url()
        self.jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "")
        self.jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.reviewer_api_key: str = os.getenv("REVIEWER_API_KEY", "")
        self.assessment_duration_minutes: int = int(
            os.getenv("ASSESSMENT_DURATION_MINUTES", "15")
        )
        raw_origins = os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
        self.cors_origins: list[str] = [
            origin.strip() for origin in raw_origins.split(",") if origin.strip()
        ]

        raw_images_dir = os.getenv("CAPTURED_IMAGES_DIR", "captured_images")
        images_path = Path(raw_images_dir)
        if not images_path.is_absolute():
            images_path = BACKEND_DIR / images_path
        self.captured_images_dir: Path = images_path.resolve()
        self.max_snapshot_size_bytes: int = int(
            os.getenv("MAX_SNAPSHOT_SIZE_BYTES", str(2 * 1024 * 1024))
        )
        self.image_retention_days: int = int(
            os.getenv("IMAGE_RETENTION_DAYS", "30")
        )

    def validate_secrets(self) -> None:
        """Ensure mandatory security secrets are configured before serving requests."""
        if not self.jwt_secret_key:
            raise RuntimeError(
                "JWT_SECRET_KEY environment variable is not set. "
                "Copy backend/.env.example to backend/.env and configure it."
            )
        if not self.reviewer_api_key:
            raise RuntimeError(
                "REVIEWER_API_KEY environment variable is not set. "
                "Copy backend/.env.example to backend/.env and configure it."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
