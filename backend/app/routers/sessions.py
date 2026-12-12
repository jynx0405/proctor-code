"""Candidate assessment session, telemetry, and submission endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    SessionCurrentResponse,
    SessionStartRequest,
    SessionStartResponse,
    SnapshotUploadResponse,
    SubmissionRequest,
    SubmissionResponse,
    TelemetryBatchRequest,
    TelemetryBatchResponse,
)
from app.security import extract_bearer_token
from app.services.session_service import (
    authenticate_session,
    build_current_session_response,
    start_assessment_session,
)
from app.services.snapshot_service import save_webcam_snapshot
from app.services.submission_service import submit_assessment_session
from app.services.telemetry_service import ingest_telemetry_batch

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("/start", response_model=SessionStartResponse, status_code=201)
def start_session(
    payload: SessionStartRequest,
    db: Session = Depends(get_db),
) -> SessionStartResponse:
    """Validate candidate onboarding details and initialize a 15-minute session."""
    return start_assessment_session(db, payload)


@router.get("/current", response_model=SessionCurrentResponse)
def get_current_session(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> SessionCurrentResponse:
    """Return authoritative state for the authenticated session (for refresh recovery)."""
    token = extract_bearer_token(authorization)
    session = authenticate_session(db, token)
    return build_current_session_response(session)


@router.post("/events", response_model=TelemetryBatchResponse)
def record_telemetry_events(
    payload: TelemetryBatchRequest,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> TelemetryBatchResponse:
    """Authenticate session and persist a batch of deduplicated telemetry events."""
    token = extract_bearer_token(authorization, payload.session_token)
    session = authenticate_session(db, token)
    return ingest_telemetry_batch(db, session, payload.events)


@router.post("/snapshot", response_model=SnapshotUploadResponse)
def upload_webcam_snapshot(
    image: UploadFile = File(...),
    snapshot_uuid: str | None = Form(default=None),
    captured_at: datetime | None = Form(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> SnapshotUploadResponse:
    """Authenticate session, validate JPEG upload, and store snapshot privately."""
    token = extract_bearer_token(authorization)
    session = authenticate_session(db, token)
    return save_webcam_snapshot(
        db=db,
        session=session,
        image=image,
        snapshot_uuid=snapshot_uuid,
        captured_at=captured_at,
    )


@router.post("/submit", response_model=SubmissionResponse)
def submit_session(
    payload: SubmissionRequest,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    """Finalize assessment session with submitted code using server-side expiry rules."""
    token = extract_bearer_token(authorization, payload.session_token)
    session = authenticate_session(db, token)
    return submit_assessment_session(db, session, payload)
