"""Pytest fixtures configuring an isolated SQLite in-memory test database and TestClient."""

import os
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TEST_IMAGES_DIR = BACKEND_DIR / "tests" / "test_captured_images"

# Configure isolated test environment BEFORE importing app modules
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-for-pytest-only"
os.environ["REVIEWER_API_KEY"] = "test-reviewer-api-key"
os.environ["ASSESSMENT_DURATION_MINUTES"] = "15"
os.environ["CAPTURED_IMAGES_DIR"] = str(TEST_IMAGES_DIR)
os.environ["MAX_SNAPSHOT_SIZE_BYTES"] = "50000"
os.environ["IMAGE_RETENTION_DAYS"] = "30"

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def reset_database():
    """Recreate a clean in-memory schema and clean test image storage per test."""
    if TEST_IMAGES_DIR.exists():
        shutil.rmtree(TEST_IMAGES_DIR)
    TEST_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    if TEST_IMAGES_DIR.exists():
        shutil.rmtree(TEST_IMAGES_DIR)


@pytest.fixture()
def db_session():
    """Provide a direct SQLAlchemy session for unit tests."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    """Provide a FastAPI TestClient wired to the isolated SQLite test database."""

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
