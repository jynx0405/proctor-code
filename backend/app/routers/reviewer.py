"""Reviewer dashboard endpoints for candidate roster and session audit inspection."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import AssessmentSession, WebcamSnapshot, ensure_utc, utc_now
from app.question_bank import QUESTION_BANK, get_question_by_id
from app.schemas import (
    CandidateOut,
    IntegrityEventOut,
    QuestionOut,
    ReviewerScoreResponse,
    ReviewerScoreUpdate,
    ReviewerSessionDetail,
    ReviewerSessionSummary,
    SubmissionOut,
    WebcamSnapshotOut,
)
from app.security import require_reviewer_auth
from app.services.flag_service import evaluate_session_flags
from app.services.session_service import get_effective_status
from app.services.snapshot_service import resolve_snapshot_file_path

router = APIRouter(
    prefix="/api/reviewer",
    tags=["reviewer"],
    dependencies=[Depends(require_reviewer_auth)],
)


@router.get("/questions", response_model=list[QuestionOut])
def list_question_bank() -> list[QuestionOut]:
    """Return the full curated list of assessment questions."""
    return [QuestionOut(**q) for q in QUESTION_BANK]


@router.get("/sessions", response_model=list[ReviewerSessionSummary])
def list_reviewer_sessions(
    status_filter: Literal["In-Progress", "Submitted", "Expired"] | None = Query(
        default=None, alias="status"
    ),
    db: Session = Depends(get_db),
) -> list[ReviewerSessionSummary]:
    """Return all assessment sessions with status and aggregated flag counts."""
    sessions = (
        db.query(AssessmentSession)
        .options(
            joinedload(AssessmentSession.candidate),
            joinedload(AssessmentSession.events),
            joinedload(AssessmentSession.submission),
            joinedload(AssessmentSession.snapshots),
        )
        .order_by(AssessmentSession.started_at.desc())
        .all()
    )

    now = utc_now()
    summaries: list[ReviewerSessionSummary] = []

    for session in sessions:
        effective_status = get_effective_status(session, now)
        if status_filter is not None and effective_status != status_filter:
            continue

        question_data = get_question_by_id(session.question_id)
        flags, _ = evaluate_session_flags(session, session.events or [], now=now)
        summaries.append(
            ReviewerSessionSummary(
                session_id=session.id,
                candidate_name=session.candidate.name,
                candidate_email=session.candidate.email,
                started_at=ensure_utc(session.started_at),
                expires_at=ensure_utc(session.expires_at),
                submitted_at=ensure_utc(session.submitted_at),
                status=effective_status,
                question_id=question_data["id"],
                question_title=question_data["title"],
                flagged_event_count=len(flags),
                flags=flags,
                score=session.score,
            )
        )

    return summaries


@router.get("/sessions/{session_id}", response_model=ReviewerSessionDetail)
def get_reviewer_session_detail(
    session_id: str,
    db: Session = Depends(get_db),
) -> ReviewerSessionDetail:
    """Return full candidate details, submission, event timeline, and flags."""
    session = (
        db.query(AssessmentSession)
        .options(
            joinedload(AssessmentSession.candidate),
            joinedload(AssessmentSession.events),
            joinedload(AssessmentSession.submission),
            joinedload(AssessmentSession.snapshots),
        )
        .filter(AssessmentSession.id == session_id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment session not found.",
        )

    now = utc_now()
    effective_status = get_effective_status(session, now)
    ordered_events = sorted(
        session.events or [],
        key=lambda ev: (ensure_utc(ev.event_timestamp), ev.id or 0),
    )
    ordered_snapshots = sorted(
        session.snapshots or [],
        key=lambda snap: (ensure_utc(snap.created_at), snap.id or 0),
    )
    flags, summary = evaluate_session_flags(
        session,
        ordered_events,
        now=now,
        webcam_snapshots=ordered_snapshots,
    )

    event_items = [
        IntegrityEventOut(
            id=event.id,
            event_uuid=event.event_uuid,
            event_type=event.event_type,
            event_timestamp=ensure_utc(event.event_timestamp),
            metadata=(
                event.event_metadata
                if isinstance(event.event_metadata, dict)
                else {"malformed_raw": str(event.event_metadata)}
            ),
        )
        for event in ordered_events
    ]

    snapshot_items = [
        WebcamSnapshotOut(
            id=snap.id,
            snapshot_uuid=snap.snapshot_uuid,
            mime_type=snap.mime_type,
            file_size=snap.file_size,
            captured_at=ensure_utc(snap.captured_at),
            created_at=ensure_utc(snap.created_at),
            image_url=f"/api/reviewer/sessions/{session.id}/snapshots/{snap.id}",
        )
        for snap in ordered_snapshots
    ]

    return ReviewerSessionDetail(
        session_id=session.id,
        candidate=CandidateOut.model_validate(session.candidate),
        started_at=ensure_utc(session.started_at),
        expires_at=ensure_utc(session.expires_at),
        submitted_at=ensure_utc(session.submitted_at),
        status=effective_status,
        consent_acknowledged=bool(session.consent_acknowledged),
        question=QuestionOut(**get_question_by_id(session.question_id)),
        score=session.score,
        submission=(
            SubmissionOut.model_validate(session.submission)
            if session.submission is not None
            else None
        ),
        events=event_items,
        webcam_snapshots=snapshot_items,
        flags=flags,
        telemetry_summary=summary,
    )


@router.get("/sessions/{session_id}/snapshots/{snapshot_id}")
def get_reviewer_snapshot_image(
    session_id: str,
    snapshot_id: int,
    db: Session = Depends(get_db),
) -> FileResponse:
    """Stream a private webcam snapshot JPEG only to an authenticated reviewer."""
    snapshot = (
        db.query(WebcamSnapshot)
        .filter(
            WebcamSnapshot.id == snapshot_id,
            WebcamSnapshot.session_id == session_id,
        )
        .first()
    )
    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webcam snapshot not found.",
        )

    file_path = resolve_snapshot_file_path(snapshot)
    return FileResponse(
        path=file_path,
        media_type=snapshot.mime_type,
        headers={"Cache-Control": "private, no-store"},
    )


@router.patch("/sessions/{session_id}/score", response_model=ReviewerScoreResponse)
def update_reviewer_session_score(
    session_id: str,
    payload: ReviewerScoreUpdate,
    db: Session = Depends(get_db),
) -> ReviewerScoreResponse:
    """Persist a manual reviewer score (0-100, or null to clear) on a session."""
    session = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.id == session_id)
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment session not found.",
        )

    session.score = payload.score
    db.commit()
    db.refresh(session)
    return ReviewerScoreResponse(session_id=session.id, score=session.score)
