"""Telemetry ingestion, validation, and deduplication service."""

from typing import Any

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AssessmentSession, IntegrityEvent, ensure_utc
from app.schemas import (
    TelemetryBatchResponse,
    TelemetryEventIn,
    TelemetryRejectedItem,
)


def ingest_telemetry_batch(
    db: Session,
    session: AssessmentSession,
    raw_events: list[dict[str, Any]],
) -> TelemetryBatchResponse:
    """Validate, deduplicate, and persist a batch of proctoring telemetry events."""
    if session.submission is not None or session.status in ("Submitted", "Expired"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Session is already finalized; telemetry is closed.",
        )

    valid_events: list[TelemetryEventIn] = []
    rejected: list[TelemetryRejectedItem] = []

    for index, raw_item in enumerate(raw_events):
        raw_uuid = (
            str(raw_item.get("event_uuid"))
            if isinstance(raw_item, dict) and raw_item.get("event_uuid") is not None
            else None
        )
        try:
            parsed = TelemetryEventIn.model_validate(raw_item)
            valid_events.append(parsed)
        except ValidationError as exc:
            first_error = exc.errors()[0] if exc.errors() else {"msg": "Invalid event"}
            rejected.append(
                TelemetryRejectedItem(
                    index=index,
                    event_uuid=raw_uuid,
                    reason=str(first_error.get("msg", "Invalid telemetry event")),
                )
            )

    if not valid_events:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": "No valid telemetry events in batch.",
                "rejected": [item.model_dump() for item in rejected],
            },
        )

    candidate_uuids = {event.event_uuid for event in valid_events}
    existing_rows = (
        db.query(IntegrityEvent.event_uuid)
        .filter(
            IntegrityEvent.session_id == session.id,
            IntegrityEvent.event_uuid.in_(candidate_uuids),
        )
        .all()
    )
    existing_uuids = {row[0] for row in existing_rows}

    seen_in_batch: set[str] = set()
    accepted = 0
    duplicates_ignored = 0

    for event in valid_events:
        if event.event_uuid in existing_uuids or event.event_uuid in seen_in_batch:
            duplicates_ignored += 1
            continue

        seen_in_batch.add(event.event_uuid)
        record = IntegrityEvent(
            event_uuid=event.event_uuid,
            session_id=session.id,
            event_type=event.event_type,
            event_timestamp=ensure_utc(event.event_timestamp),
            event_metadata=event.metadata,
        )
        db.add(record)
        accepted += 1

    try:
        db.commit()
    except IntegrityError:
        # Handle concurrent batch delivery race by inserting row-by-row safely
        db.rollback()
        accepted = 0
        duplicates_ignored = 0
        seen_retry: set[str] = set()
        for event in valid_events:
            if event.event_uuid in seen_retry:
                duplicates_ignored += 1
                continue
            seen_retry.add(event.event_uuid)
            exists = (
                db.query(IntegrityEvent.id)
                .filter(
                    IntegrityEvent.session_id == session.id,
                    IntegrityEvent.event_uuid == event.event_uuid,
                )
                .first()
            )
            if exists:
                duplicates_ignored += 1
                continue
            db.add(
                IntegrityEvent(
                    event_uuid=event.event_uuid,
                    session_id=session.id,
                    event_type=event.event_type,
                    event_timestamp=ensure_utc(event.event_timestamp),
                    event_metadata=event.metadata,
                )
            )
            try:
                db.commit()
                accepted += 1
            except IntegrityError:
                db.rollback()
                duplicates_ignored += 1

    return TelemetryBatchResponse(
        accepted=accepted,
        duplicates_ignored=duplicates_ignored,
        rejected=rejected,
    )
