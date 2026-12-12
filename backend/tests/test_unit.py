"""Unit tests for timing, validation, deduplication, submissions, and flag rules."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.config import get_settings
from app.models import AssessmentSession, Candidate, IntegrityEvent, WebcamSnapshot
from app.question_bank import QUESTION_BANK, get_question_by_id, pick_random_question
from app.schemas import SubmissionRequest, TelemetryEventIn
from app.services.flag_service import evaluate_session_flags
from app.services.session_service import (
    compute_expiry,
    compute_remaining_seconds,
    get_effective_status,
)
from app.services.snapshot_service import cleanup_expired_snapshots
from app.services.submission_service import submit_assessment_session
from app.services.telemetry_service import ingest_telemetry_batch


def test_session_expiry_calculation():
    start = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    expiry = compute_expiry(start, 15)
    assert expiry == datetime(2026, 12, 12, 10, 15, 0, tzinfo=timezone.utc)


def test_remaining_time_calculation():
    expiry = datetime(2026, 12, 12, 10, 15, 0, tzinfo=timezone.utc)

    assert compute_remaining_seconds(expiry, datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)) == 900
    assert compute_remaining_seconds(expiry, datetime(2026, 12, 12, 10, 14, 59, tzinfo=timezone.utc)) == 1
    assert compute_remaining_seconds(expiry, expiry) == 0
    assert compute_remaining_seconds(expiry, expiry + timedelta(seconds=30)) == 0


def test_submission_status_validation_and_late_detection(db_session):
    candidate = Candidate(name="Alice", email="alice@example.com")
    db_session.add(candidate)
    db_session.flush()

    now = datetime.now(timezone.utc)
    active_session = AssessmentSession(
        candidate_id=candidate.id,
        session_token_hash="hash-1",
        started_at=now - timedelta(minutes=5),
        expires_at=now + timedelta(minutes=10),
        status="In-Progress",
        consent_acknowledged=True,
    )
    expired_session = AssessmentSession(
        candidate_id=candidate.id,
        session_token_hash="hash-2",
        started_at=now - timedelta(minutes=20),
        expires_at=now - timedelta(minutes=5),
        status="In-Progress",
        consent_acknowledged=True,
    )
    db_session.add_all([active_session, expired_session])
    db_session.commit()

    assert get_effective_status(active_session, now) == "In-Progress"
    assert get_effective_status(expired_session, now) == "Expired"

    on_time_resp = submit_assessment_session(
        db_session,
        active_session,
        SubmissionRequest(code="print(1)", language="python"),
    )
    assert on_time_resp.status == "Submitted"
    assert on_time_resp.late_submission is False

    late_resp = submit_assessment_session(
        db_session,
        expired_session,
        SubmissionRequest(code="print(2)", language="python", is_auto_submit=True),
    )
    assert late_resp.status == "Expired"
    assert late_resp.late_submission is True

    with pytest.raises(HTTPException) as exc_info:
        submit_assessment_session(
            db_session,
            active_session,
            SubmissionRequest(code="print(3)", language="python"),
        )
    assert exc_info.value.status_code == 409


def test_telemetry_event_validation_and_clipboard_sanitization():
    valid_paste = TelemetryEventIn(
        event_uuid="evt-1",
        event_type="clipboard_paste",
        event_timestamp=datetime.now(timezone.utc),
        metadata={"char_count": 42, "text": "SECRET CLIPBOARD CONTENT"},
    )
    # Raw clipboard text must never be retained
    assert valid_paste.metadata == {"char_count": 42}

    empty_paste = TelemetryEventIn(
        event_uuid="evt-2",
        event_type="clipboard_paste",
        event_timestamp=datetime.now(timezone.utc),
        metadata={"char_count": 0},
    )
    assert empty_paste.metadata["char_count"] == 0

    with pytest.raises(ValidationError):
        TelemetryEventIn(
            event_uuid="evt-3",
            event_type="invalid_event_type",
            event_timestamp=datetime.now(timezone.utc),
            metadata={},
        )

    with pytest.raises(ValidationError):
        TelemetryEventIn(
            event_uuid="evt-4",
            event_type="clipboard_paste",
            event_timestamp=datetime.now(timezone.utc),
            metadata={"char_count": -5},
        )


def test_duplicate_event_prevention(db_session):
    candidate = Candidate(name="Bob", email="bob@example.com")
    db_session.add(candidate)
    db_session.flush()

    now = datetime.now(timezone.utc)
    session = AssessmentSession(
        candidate_id=candidate.id,
        session_token_hash="hash-dup",
        started_at=now,
        expires_at=now + timedelta(minutes=15),
        status="In-Progress",
        consent_acknowledged=True,
    )
    db_session.add(session)
    db_session.commit()

    batch = [
        {
            "event_uuid": "dup-uuid-1",
            "event_type": "integrity_blur",
            "event_timestamp": now.isoformat(),
            "metadata": {"trigger": "blur"},
        },
        {
            "event_uuid": "dup-uuid-1",
            "event_type": "integrity_blur",
            "event_timestamp": now.isoformat(),
            "metadata": {"trigger": "blur"},
        },
    ]
    res1 = ingest_telemetry_batch(db_session, session, batch)
    assert res1.accepted == 1
    assert res1.duplicates_ignored == 1

    res2 = ingest_telemetry_batch(db_session, session, [batch[0]])
    assert res2.accepted == 0
    assert res2.duplicates_ignored == 1


def test_flag_aggregation_rules_and_malformed_safety():
    start = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    expires = start + timedelta(minutes=15)
    submitted = expires + timedelta(seconds=12)

    session = AssessmentSession(
        id="sess-flags",
        candidate_id=1,
        session_token_hash="h",
        started_at=start,
        expires_at=expires,
        submitted_at=submitted,
        status="Expired",
        consent_acknowledged=True,
    )

    events = [
        IntegrityEvent(id=1, event_uuid="b1", session_id="sess-flags", event_type="integrity_blur", event_timestamp=start + timedelta(seconds=10), event_metadata={}),
        IntegrityEvent(id=2, event_uuid="b2", session_id="sess-flags", event_type="integrity_blur", event_timestamp=start + timedelta(seconds=20), event_metadata={}),
        IntegrityEvent(id=3, event_uuid="b3", session_id="sess-flags", event_type="integrity_blur", event_timestamp=start + timedelta(seconds=30), event_metadata={}),
        IntegrityEvent(id=4, event_uuid="b4", session_id="sess-flags", event_type="integrity_blur", event_timestamp=start + timedelta(seconds=40), event_metadata={}),
        IntegrityEvent(id=5, event_uuid="p1", session_id="sess-flags", event_type="clipboard_paste", event_timestamp=start + timedelta(seconds=50), event_metadata={"char_count": 150}),
        # Malformed metadata must not crash flag aggregation
        IntegrityEvent(id=6, event_uuid="bad", session_id="sess-flags", event_type="clipboard_paste", event_timestamp=start + timedelta(seconds=55), event_metadata=None),
    ]

    flags, summary = evaluate_session_flags(session, events, now=submitted)
    codes = {f.code for f in flags}

    assert "HIGH_TAB_SWITCH" in codes
    assert "LARGE_PASTE" in codes
    assert "TELEMETRY_INCOMPLETE" in codes
    assert "LATE_SUBMISSION" in codes
    assert summary.tab_switches == 4
    assert summary.large_pastes == 1
    assert summary.malformed_events == 1


def test_camera_issue_flags_and_snapshot_retention_cleanup(db_session):
    candidate = Candidate(name="Retention User", email="ret@example.com")
    db_session.add(candidate)
    db_session.flush()

    now = datetime.now(timezone.utc)
    session = AssessmentSession(
        id="sess-ret",
        candidate_id=candidate.id,
        session_token_hash="hash-ret",
        started_at=now - timedelta(minutes=2),
        expires_at=now + timedelta(minutes=13),
        status="In-Progress",
        consent_acknowledged=True,
    )
    db_session.add(session)
    db_session.flush()

    images_dir = get_settings().captured_images_dir
    sess_dir = images_dir / session.id
    sess_dir.mkdir(parents=True, exist_ok=True)
    old_file = sess_dir / "old.jpg"
    new_file = sess_dir / "new.jpg"
    old_file.write_bytes(b"\xff\xd8\xff\xe0old")
    new_file.write_bytes(b"\xff\xd8\xff\xe0new")

    old_snap = WebcamSnapshot(
        snapshot_uuid="old",
        session_id=session.id,
        file_path=f"{session.id}/old.jpg",
        mime_type="image/jpeg",
        file_size=8,
        created_at=now - timedelta(days=45),
    )
    new_snap = WebcamSnapshot(
        snapshot_uuid="new",
        session_id=session.id,
        file_path=f"{session.id}/new.jpg",
        mime_type="image/jpeg",
        file_size=8,
        created_at=now - timedelta(days=2),
    )
    db_session.add_all([old_snap, new_snap])
    db_session.commit()

    removed = cleanup_expired_snapshots(db_session, retention_days=30)
    assert removed == 1
    assert not old_file.exists()
    assert new_file.exists()

    remaining_snaps = db_session.query(WebcamSnapshot).all()
    assert len(remaining_snaps) == 1
    assert remaining_snaps[0].snapshot_uuid == "new"

    cam_events = [
        IntegrityEvent(
            id=10,
            event_uuid="cam-denied",
            session_id=session.id,
            event_type="camera_permission_denied",
            event_timestamp=now,
            event_metadata={"error_name": "NotAllowedError"},
        )
    ]
    flags, summary = evaluate_session_flags(
        session,
        cam_events,
        now=now,
        webcam_snapshots=remaining_snaps,
    )
    codes = {f.code for f in flags}
    assert "CAMERA_ISSUE" in codes
    assert "TELEMETRY_INCOMPLETE" not in codes
    assert summary.camera_issues == 1
    assert summary.webcam_snapshots == 1


def test_question_bank_random_selection_and_fallback():
    assert len(QUESTION_BANK) == 15
    valid_ids = {q["id"] for q in QUESTION_BANK}
    assert len(valid_ids) == 15

    for q in QUESTION_BANK:
        assert q["title"]
        assert q["difficulty"] in ("Easy", "Medium", "Hard")
        assert len(q["examples"]) >= 2
        assert len(q["constraints"]) >= 1
        assert set(q["starter_templates"].keys()) == {"python", "cpp", "javascript"}

    for _ in range(25):
        picked = pick_random_question()
        assert picked["id"] in valid_ids

    assert get_question_by_id("valid-parentheses")["title"] == "Valid Parentheses"
    assert get_question_by_id("merge-intervals")["title"] == "Merge Intervals"
    assert get_question_by_id(None)["id"] == "two-sum"
    assert get_question_by_id("non-existent-id")["id"] == "two-sum"
