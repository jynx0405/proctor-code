"""Final code submission lifecycle and authoritative server-side expiry checks."""

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AssessmentSession, Submission, ensure_utc, utc_now
from app.schemas import SubmissionOut, SubmissionRequest, SubmissionResponse


def submit_assessment_session(
    db: Session,
    session: AssessmentSession,
    payload: SubmissionRequest,
) -> SubmissionResponse:
    """Persist final code submission once and finalize session status."""
    if (
        session.submission is not None
        or session.status == "Submitted"
        or (session.status == "Expired" and session.submitted_at is not None)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assessment session has already been finalized.",
        )

    now = utc_now()
    expires_at = ensure_utc(session.expires_at)
    is_late = now > expires_at
    final_status = "Expired" if is_late else "Submitted"

    submission = Submission(
        session_id=session.id,
        code=payload.code,
        language=payload.language,
        submitted_at=now,
    )
    session.status = final_status
    session.submitted_at = now
    db.add(submission)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assessment session has already been finalized.",
        ) from exc

    db.refresh(submission)
    db.refresh(session)

    message = (
        "Assessment expired before submission; code was recorded and session marked Expired."
        if is_late
        else "Assessment submitted successfully."
    )

    return SubmissionResponse(
        session_id=session.id,
        status=session.status,
        submitted_at=ensure_utc(session.submitted_at),
        expires_at=expires_at,
        late_submission=is_late,
        message=message,
        submission=SubmissionOut.model_validate(submission),
    )
