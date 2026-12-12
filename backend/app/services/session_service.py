"""Session lifecycle business logic and authoritative timing calculations."""

import math
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AssessmentSession, Candidate, ensure_utc, utc_now
from app.question_bank import get_question_by_id, pick_random_question
from app.schemas import (
    CandidateOut,
    QuestionOut,
    SessionCurrentResponse,
    SessionStartRequest,
    SessionStartResponse,
    SubmissionOut,
)
from app.security import create_session_token, decode_session_token, hash_token


def compute_expiry(started_at: datetime, duration_minutes: int) -> datetime:
    """Compute authoritative server-side expiration timestamp."""
    return ensure_utc(started_at) + timedelta(minutes=duration_minutes)


def compute_remaining_seconds(
    expires_at: datetime,
    now: datetime | None = None,
) -> int:
    """Compute whole remaining seconds until expiry, clamped at zero."""
    current = ensure_utc(now) if now is not None else utc_now()
    expiry = ensure_utc(expires_at)
    delta = (expiry - current).total_seconds()
    if delta <= 0:
        return 0
    return int(math.ceil(delta))


def get_effective_status(
    session: AssessmentSession,
    now: datetime | None = None,
) -> str:
    """Return authoritative session status considering server-side expiry."""
    if session.status in ("Submitted", "Expired"):
        return session.status
    current = ensure_utc(now) if now is not None else utc_now()
    if current > ensure_utc(session.expires_at):
        return "Expired"
    return "In-Progress"


def start_assessment_session(
    db: Session,
    payload: SessionStartRequest,
) -> SessionStartResponse:
    """Create or update candidate record and initialize a timed assessment session."""
    settings = get_settings()
    duration_minutes = settings.assessment_duration_minutes
    duration_seconds = duration_minutes * 60

    candidate = (
        db.query(Candidate)
        .filter(Candidate.email == payload.email)
        .first()
    )
    if candidate is None:
        candidate = Candidate(
            name=payload.name,
            email=payload.email,
            created_at=utc_now(),
        )
        db.add(candidate)
        db.flush()
    else:
        if candidate.name != payload.name:
            candidate.name = payload.name
            db.flush()

    started_at = utc_now()
    expires_at = compute_expiry(started_at, duration_minutes)
    chosen_question = pick_random_question()

    session = AssessmentSession(
        candidate_id=candidate.id,
        session_token_hash="pending",
        started_at=started_at,
        expires_at=expires_at,
        status="In-Progress",
        consent_acknowledged=True,
        question_id=chosen_question["id"],
    )
    db.add(session)
    db.flush()

    raw_token = create_session_token(
        session_id=session.id,
        candidate_id=candidate.id,
        expires_at=expires_at,
    )
    session.session_token_hash = hash_token(raw_token)
    db.commit()
    db.refresh(session)
    db.refresh(candidate)

    now = utc_now()
    return SessionStartResponse(
        session_id=session.id,
        session_token=raw_token,
        candidate=CandidateOut.model_validate(candidate),
        started_at=ensure_utc(session.started_at),
        expires_at=ensure_utc(session.expires_at),
        duration_seconds=duration_seconds,
        remaining_seconds=compute_remaining_seconds(session.expires_at, now),
        status=session.status,
        consent_acknowledged=bool(session.consent_acknowledged),
        server_time=now,
        question=QuestionOut(**chosen_question),
    )


def authenticate_session(db: Session, token: str) -> AssessmentSession:
    """Authenticate a session token against JWT signature and stored token hash."""
    claims = decode_session_token(token)
    session_id = claims.get("sub")

    session = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.id == session_id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Assessment session not found.",
        )

    expected_hash = hash_token(token)
    if session.session_token_hash != expected_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token does not match active session.",
        )
    return session


def build_current_session_response(
    session: AssessmentSession,
) -> SessionCurrentResponse:
    """Build current session state response for workspace restoration on refresh."""
    settings = get_settings()
    now = utc_now()
    remaining = compute_remaining_seconds(session.expires_at, now)
    effective_status = get_effective_status(session, now)

    return SessionCurrentResponse(
        session_id=session.id,
        candidate=CandidateOut.model_validate(session.candidate),
        started_at=ensure_utc(session.started_at),
        expires_at=ensure_utc(session.expires_at),
        submitted_at=ensure_utc(session.submitted_at),
        duration_seconds=settings.assessment_duration_minutes * 60,
        remaining_seconds=remaining,
        is_expired=remaining == 0,
        status=effective_status,
        consent_acknowledged=bool(session.consent_acknowledged),
        server_time=now,
        question=QuestionOut(**get_question_by_id(session.question_id)),
        submission=(
            SubmissionOut.model_validate(session.submission)
            if session.submission is not None
            else None
        ),
    )
