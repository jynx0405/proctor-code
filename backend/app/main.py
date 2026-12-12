"""FastAPI application entry point, CORS setup, and database initialization."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import reviewer, sessions
from app.services.snapshot_service import cleanup_expired_snapshots


def _ensure_schema_columns() -> None:
    """Apply lightweight additive column migrations for existing MySQL tables."""
    inspector = inspect(engine)
    if "sessions" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("sessions")}
        if "question_id" not in existing_cols:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE sessions ADD COLUMN question_id VARCHAR(64) NULL")
                )


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables, private image directory, and run retention cleanup."""
    settings = get_settings()
    settings.validate_secrets()
    settings.captured_images_dir.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    _ensure_schema_columns()
    with SessionLocal() as db:
        cleanup_expired_snapshots(db, settings.image_retention_days)
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Proctored timed coding assessment backend API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sessions.router)
app.include_router(reviewer.router)


@app.get("/api/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Simple liveness check endpoint."""
    return {"status": "ok"}
