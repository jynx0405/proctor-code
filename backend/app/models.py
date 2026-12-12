"""SQLAlchemy ORM models for candidates, sessions, telemetry events, and submissions."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive datetimes (e.g. from MySQL/SQLite) to timezone-aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class Candidate(Base):
    """Registered assessment candidate."""

    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    sessions = relationship(
        "AssessmentSession",
        back_populates="candidate",
        cascade="all, delete-orphan",
    )


class AssessmentSession(Base):
    """Timed proctored assessment session bound to a candidate."""

    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    candidate_id = Column(
        Integer,
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_token_hash = Column(String(64), nullable=False, unique=True, index=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(32), nullable=False, default="In-Progress", index=True)
    consent_acknowledged = Column(Boolean, nullable=False, default=False)
    question_id = Column(String(64), nullable=True, default="two-sum")
    score = Column(Float, nullable=True)

    candidate = relationship("Candidate", back_populates="sessions")
    events = relationship(
        "IntegrityEvent",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="IntegrityEvent.event_timestamp.asc(), IntegrityEvent.id.asc()",
    )
    submission = relationship(
        "Submission",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )
    snapshots = relationship(
        "WebcamSnapshot",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="WebcamSnapshot.created_at.asc(), WebcamSnapshot.id.asc()",
    )


class IntegrityEvent(Base):
    """Client-side proctoring telemetry event recorded during a session."""

    __tablename__ = "integrity_events"
    __table_args__ = (
        UniqueConstraint("session_id", "event_uuid", name="uq_session_event_uuid"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_uuid = Column(String(64), nullable=False)
    session_id = Column(
        String(36),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type = Column(String(64), nullable=False, index=True)
    event_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    event_metadata = Column("metadata", JSON, nullable=False, default=dict)

    session = relationship("AssessmentSession", back_populates="events")


class Submission(Base):
    """Final code submission for a session (at most one per session)."""

    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        String(36),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    code = Column(Text, nullable=False)
    language = Column(String(32), nullable=False)
    submitted_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    session = relationship("AssessmentSession", back_populates="submission")


class WebcamSnapshot(Base):
    """Metadata for a real webcam JPEG snapshot stored in private filesystem storage."""

    __tablename__ = "webcam_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "snapshot_uuid",
            name="uq_session_snapshot_uuid",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_uuid = Column(String(64), nullable=False)
    session_id = Column(
        String(36),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_path = Column(String(512), nullable=False)
    mime_type = Column(String(64), nullable=False, default="image/jpeg")
    file_size = Column(Integer, nullable=False)
    captured_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    session = relationship("AssessmentSession", back_populates="snapshots")
