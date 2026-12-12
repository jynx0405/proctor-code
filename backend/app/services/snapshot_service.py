"""Real webcam JPEG snapshot validation, private disk storage, and retention cleanup."""

import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AssessmentSession, WebcamSnapshot, ensure_utc, utc_now
from app.schemas import SnapshotUploadResponse

ALLOWED_JPEG_MIMES = {"image/jpeg", "image/jpg"}
JPEG_MAGIC_PREFIX = b"\xff\xd8\xff"
SAFE_UUID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _normalize_snapshot_uuid(snapshot_uuid: str | None) -> str:
    if snapshot_uuid is None or not snapshot_uuid.strip():
        return str(uuid.uuid4())
    cleaned = snapshot_uuid.strip()
    if not SAFE_UUID_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid snapshot_uuid format.",
        )
    return cleaned


def _validate_jpeg_upload(image: UploadFile, max_size_bytes: int) -> bytes:
    raw_content_type = (image.content_type or "").split(";")[0].strip().lower()
    if raw_content_type not in ALLOWED_JPEG_MIMES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported media type. Only image/jpeg snapshots are accepted.",
        )

    raw_bytes = image.file.read(max_size_bytes + 1)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded snapshot file is empty.",
        )
    if len(raw_bytes) > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Snapshot exceeds maximum size of {max_size_bytes} bytes.",
        )
    if not raw_bytes.startswith(JPEG_MAGIC_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file content is not a valid JPEG image.",
        )
    return raw_bytes


def save_webcam_snapshot(
    db: Session,
    session: AssessmentSession,
    image: UploadFile,
    snapshot_uuid: str | None = None,
    captured_at: datetime | None = None,
) -> SnapshotUploadResponse:
    """Validate and persist a webcam JPEG snapshot into private session-scoped storage."""
    if session.submission is not None or session.status in ("Submitted", "Expired"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Session is already finalized; snapshot uploads are closed.",
        )

    if not session.consent_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Webcam consent has not been acknowledged for this session.",
        )

    safe_uuid = _normalize_snapshot_uuid(snapshot_uuid)

    existing = (
        db.query(WebcamSnapshot)
        .filter(
            WebcamSnapshot.session_id == session.id,
            WebcamSnapshot.snapshot_uuid == safe_uuid,
        )
        .first()
    )
    if existing is not None:
        return SnapshotUploadResponse(
            id=existing.id,
            snapshot_uuid=existing.snapshot_uuid,
            session_id=existing.session_id,
            mime_type=existing.mime_type,
            file_size=existing.file_size,
            captured_at=ensure_utc(existing.captured_at),
            created_at=ensure_utc(existing.created_at),
            duplicate=True,
        )

    settings = get_settings()
    raw_bytes = _validate_jpeg_upload(image, settings.max_snapshot_size_bytes)

    base_dir = settings.captured_images_dir.resolve()
    session_dir = (base_dir / session.id).resolve()
    if not session_dir.is_relative_to(base_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid session storage path.",
        )
    session_dir.mkdir(parents=True, exist_ok=True)

    relative_path = f"{session.id}/{safe_uuid}.jpg"
    target_path = (base_dir / relative_path).resolve()
    if not target_path.is_relative_to(session_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid snapshot storage path.",
        )

    target_path.write_bytes(raw_bytes)

    record = WebcamSnapshot(
        snapshot_uuid=safe_uuid,
        session_id=session.id,
        file_path=relative_path,
        mime_type="image/jpeg",
        file_size=len(raw_bytes),
        captured_at=ensure_utc(captured_at),
        created_at=utc_now(),
    )
    db.add(record)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing_after_race = (
            db.query(WebcamSnapshot)
            .filter(
                WebcamSnapshot.session_id == session.id,
                WebcamSnapshot.snapshot_uuid == safe_uuid,
            )
            .first()
        )
        if existing_after_race is not None:
            return SnapshotUploadResponse(
                id=existing_after_race.id,
                snapshot_uuid=existing_after_race.snapshot_uuid,
                session_id=existing_after_race.session_id,
                mime_type=existing_after_race.mime_type,
                file_size=existing_after_race.file_size,
                captured_at=ensure_utc(existing_after_race.captured_at),
                created_at=ensure_utc(existing_after_race.created_at),
                duplicate=True,
            )
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        raise

    db.refresh(record)
    return SnapshotUploadResponse(
        id=record.id,
        snapshot_uuid=record.snapshot_uuid,
        session_id=record.session_id,
        mime_type=record.mime_type,
        file_size=record.file_size,
        captured_at=ensure_utc(record.captured_at),
        created_at=ensure_utc(record.created_at),
        duplicate=False,
    )


def resolve_snapshot_file_path(snapshot: WebcamSnapshot) -> Path:
    """Resolve a stored snapshot's private filesystem path safely."""
    settings = get_settings()
    base_dir = settings.captured_images_dir.resolve()
    candidate_path = (base_dir / snapshot.file_path).resolve()

    if not candidate_path.is_relative_to(base_dir) or not candidate_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snapshot image file not found.",
        )
    return candidate_path


def cleanup_expired_snapshots(
    db: Session,
    retention_days: int | None = None,
) -> int:
    """Delete webcam snapshot files and DB records older than retention_days."""
    settings = get_settings()
    days = settings.image_retention_days if retention_days is None else retention_days
    if days <= 0:
        return 0

    cutoff = utc_now() - timedelta(days=days)
    expired_rows = (
        db.query(WebcamSnapshot)
        .filter(WebcamSnapshot.created_at < cutoff)
        .all()
    )
    if not expired_rows:
        return 0

    base_dir = settings.captured_images_dir.resolve()
    removed = 0
    for row in expired_rows:
        file_path = (base_dir / row.file_path).resolve()
        if file_path.is_relative_to(base_dir) and file_path.is_file():
            file_path.unlink(missing_ok=True)
        db.delete(row)
        removed += 1

    db.commit()
    return removed
