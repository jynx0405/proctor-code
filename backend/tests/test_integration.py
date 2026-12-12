"""Integration tests covering the full candidate and reviewer assessment lifecycle."""

from datetime import timedelta
import io

from PIL import Image

from app.config import get_settings
from app.models import AssessmentSession, WebcamSnapshot, ensure_utc, utc_now

REVIEWER_HEADERS = {"X-Reviewer-Key": "test-reviewer-api-key"}


def _make_jpeg_bytes(color=(234, 88, 12)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color=color).save(buf, format="JPEG")
    return buf.getvalue()


def test_complete_assessment_workflow_and_double_submit(client):
    # 1. Start candidate session (UC-01)
    start_resp = client.post(
        "/api/sessions/start",
        json={
            "name": "Priya Sharma",
            "email": "Priya.Sharma@Example.com",
            "webcam_consent": True,
            "screen_consent": True,
            "consent_acknowledged": True,
        },
    )
    assert start_resp.status_code == 201
    start_data = start_resp.json()
    session_id = start_data["session_id"]
    token = start_data["session_token"]
    assert start_data["duration_seconds"] == 900
    assert start_data["status"] == "In-Progress"
    assert start_data["candidate"]["email"] == "priya.sharma@example.com"

    auth_headers = {"Authorization": f"Bearer {token}"}

    # 2. Verify session creation & current endpoint for refresh recovery
    current_resp = client.get("/api/sessions/current", headers=auth_headers)
    assert current_resp.status_code == 200
    assert current_resp.json()["session_id"] == session_id
    assert current_resp.json()["remaining_seconds"] > 0

    now = utc_now()

    # 3 & 4. Send integrity_blur and integrity_focus events (UC-02)
    events_resp = client.post(
        "/api/sessions/events",
        headers=auth_headers,
        json={
            "events": [
                {
                    "event_uuid": "evt-blur-1",
                    "event_type": "integrity_blur",
                    "event_timestamp": (now + timedelta(seconds=1)).isoformat(),
                    "metadata": {"trigger": "blur", "visibility_state": "hidden"},
                },
                {
                    "event_uuid": "evt-focus-1",
                    "event_type": "integrity_focus",
                    "event_timestamp": (now + timedelta(seconds=3)).isoformat(),
                    "metadata": {"trigger": "focus", "visibility_state": "visible"},
                },
                {
                    "event_uuid": "evt-snap-1",
                    "event_type": "snapshot",
                    "event_timestamp": (now + timedelta(seconds=4)).isoformat(),
                    "metadata": {"mock": True, "sequence": 1},
                },
            ]
        },
    )
    assert events_resp.status_code == 200
    assert events_resp.json()["accepted"] == 3

    # 5. Send clipboard_paste event (UC-03) and verify duplicate suppression
    paste_resp = client.post(
        "/api/sessions/events",
        headers=auth_headers,
        json={
            "events": [
                {
                    "event_uuid": "evt-paste-1",
                    "event_type": "clipboard_paste",
                    "event_timestamp": (now + timedelta(seconds=5)).isoformat(),
                    "metadata": {
                        "char_count": 140,
                        "text": "def two_sum(): pass # should be stripped",
                    },
                },
                {
                    "event_uuid": "evt-blur-1",
                    "event_type": "integrity_blur",
                    "event_timestamp": (now + timedelta(seconds=1)).isoformat(),
                    "metadata": {"trigger": "blur"},
                },
            ]
        },
    )
    assert paste_resp.status_code == 200
    assert paste_resp.json()["accepted"] == 1
    assert paste_resp.json()["duplicates_ignored"] == 1

    # 6. Submit code (UC-05)
    submitted_code = "def two_sum(nums, target):\n    return [0, 1]\n"
    submit_resp = client.post(
        "/api/sessions/submit",
        headers=auth_headers,
        json={"code": submitted_code, "language": "python"},
    )
    assert submit_resp.status_code == 200
    submit_data = submit_resp.json()
    assert submit_data["status"] == "Submitted"
    assert submit_data["late_submission"] is False

    # 7. Attempt second submission -> must return HTTP 409 Conflict
    second_submit = client.post(
        "/api/sessions/submit",
        headers=auth_headers,
        json={"code": "modified", "language": "python"},
    )
    assert second_submit.status_code == 409

    # 8. Retrieve reviewer roster and session details (UC-06)
    roster_resp = client.get("/api/reviewer/sessions", headers=REVIEWER_HEADERS)
    assert roster_resp.status_code == 200
    roster = roster_resp.json()
    assert len(roster) == 1
    assert roster[0]["session_id"] == session_id
    assert roster[0]["status"] == "Submitted"
    assert roster[0]["flagged_event_count"] >= 1

    detail_resp = client.get(
        f"/api/reviewer/sessions/{session_id}",
        headers=REVIEWER_HEADERS,
    )
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    # 9. Verify submitted code, timeline chronological order, and sanitized paste metadata
    assert detail["submission"]["code"] == submitted_code
    assert detail["submission"]["language"] == "python"
    assert len(detail["events"]) == 4
    timestamps = [ev["event_timestamp"] for ev in detail["events"]]
    assert timestamps == sorted(timestamps)
    paste_events = [ev for ev in detail["events"] if ev["event_type"] == "clipboard_paste"]
    assert len(paste_events) == 1
    assert paste_events[0]["metadata"]["char_count"] == 140
    assert "text" not in paste_events[0]["metadata"]
    assert any(flag["code"] == "LARGE_PASTE" for flag in detail["flags"])


def test_onboarding_validation_rejects_invalid_and_unconsented_requests(client):
    # Empty name
    r1 = client.post(
        "/api/sessions/start",
        json={"name": "   ", "email": "a@b.com", "consent_acknowledged": True},
    )
    assert r1.status_code == 422

    # Invalid email
    r2 = client.post(
        "/api/sessions/start",
        json={"name": "Test User", "email": "not-an-email", "consent_acknowledged": True},
    )
    assert r2.status_code == 422

    # Missing consent
    r3 = client.post(
        "/api/sessions/start",
        json={"name": "Test User", "email": "test@example.com", "consent_acknowledged": False},
    )
    assert r3.status_code == 422


def test_expired_session_and_late_submission_handling(client, db_session):
    start_resp = client.post(
        "/api/sessions/start",
        json={
            "name": "Late Candidate",
            "email": "late@example.com",
            "consent_acknowledged": True,
        },
    )
    assert start_resp.status_code == 201
    session_id = start_resp.json()["session_id"]
    token = start_resp.json()["session_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # Simulate authoritative server expiration
    session_row = (
        db_session.query(AssessmentSession)
        .filter(AssessmentSession.id == session_id)
        .first()
    )
    session_row.started_at = utc_now() - timedelta(minutes=16)
    session_row.expires_at = utc_now() - timedelta(seconds=15)
    db_session.commit()

    current_resp = client.get("/api/sessions/current", headers=auth_headers)
    assert current_resp.status_code == 200
    assert current_resp.json()["is_expired"] is True
    assert current_resp.json()["remaining_seconds"] == 0
    assert current_resp.json()["status"] == "Expired"

    # Auto-submit arriving after expiry is recorded as Expired and flagged LATE_SUBMISSION
    submit_resp = client.post(
        "/api/sessions/submit",
        headers=auth_headers,
        json={"code": "function twoSum() {}", "language": "javascript", "is_auto_submit": True},
    )
    assert submit_resp.status_code == 200
    assert submit_resp.json()["status"] == "Expired"
    assert submit_resp.json()["late_submission"] is True

    # Duplicate submit after expiry returns 409
    dup_submit = client.post(
        "/api/sessions/submit",
        headers=auth_headers,
        json={"code": "retry", "language": "javascript"},
    )
    assert dup_submit.status_code == 409

    detail_resp = client.get(
        f"/api/reviewer/sessions/{session_id}",
        headers=REVIEWER_HEADERS,
    )
    assert detail_resp.status_code == 200
    flag_codes = {f["code"] for f in detail_resp.json()["flags"]}
    assert "LATE_SUBMISSION" in flag_codes
    assert "TELEMETRY_INCOMPLETE" in flag_codes
    assert detail_resp.json()["telemetry_summary"]["telemetry_missing"] is True


def test_reviewer_auth_and_invalid_telemetry_payloads(client):
    # Reviewer endpoint rejects missing or wrong key
    assert client.get("/api/reviewer/sessions").status_code == 401
    assert (
        client.get("/api/reviewer/sessions", headers={"X-Reviewer-Key": "wrong"}).status_code
        == 403
    )

    # Tampered session token rejected
    assert (
        client.get(
            "/api/sessions/current",
            headers={"Authorization": "Bearer tampered.jwt.token"},
        ).status_code
        == 401
    )

    start_resp = client.post(
        "/api/sessions/start",
        json={
            "name": "Validator Check",
            "email": "validator@example.com",
            "consent_acknowledged": True,
        },
    )
    token = start_resp.json()["session_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # All-invalid telemetry batch -> 422
    bad_batch = client.post(
        "/api/sessions/events",
        headers=auth_headers,
        json={
            "events": [
                {
                    "event_uuid": "bad-1",
                    "event_type": "unknown_type",
                    "event_timestamp": utc_now().isoformat(),
                    "metadata": {},
                }
            ]
        },
    )
    assert bad_batch.status_code == 422

    # Mixed batch -> accepts valid event and reports malformed event gracefully
    mixed_batch = client.post(
        "/api/sessions/events",
        headers=auth_headers,
        json={
            "events": [
                {
                    "event_uuid": "bad-2",
                    "event_type": "clipboard_paste",
                    "event_timestamp": utc_now().isoformat(),
                    "metadata": {"char_count": "not-a-number"},
                },
                {
                    "event_uuid": "good-1",
                    "event_type": "integrity_blur",
                    "event_timestamp": utc_now().isoformat(),
                    "metadata": {"trigger": "blur"},
                },
                {
                    "event_uuid": "good-empty-paste",
                    "event_type": "clipboard_paste",
                    "event_timestamp": (utc_now() + timedelta(seconds=1)).isoformat(),
                    "metadata": {"char_count": 0, "clipboard_accessible": False},
                },
            ]
        },
    )
    assert mixed_batch.status_code == 200
    mixed_data = mixed_batch.json()
    assert mixed_data["accepted"] == 2
    assert len(mixed_data["rejected"]) == 1

    # Reviewer filter & missing session check
    in_prog = client.get("/api/reviewer/sessions?status=In-Progress", headers=REVIEWER_HEADERS)
    assert in_prog.status_code == 200
    assert len(in_prog.json()) == 1

    submitted_only = client.get("/api/reviewer/sessions?status=Submitted", headers=REVIEWER_HEADERS)
    assert submitted_only.status_code == 200
    assert len(submitted_only.json()) == 0

    missing_detail = client.get("/api/reviewer/sessions/non-existent-id", headers=REVIEWER_HEADERS)
    assert missing_detail.status_code == 404


def test_real_webcam_snapshot_upload_security_and_audit(client, db_session):
    start_resp = client.post(
        "/api/sessions/start",
        json={
            "name": "Webcam Candidate",
            "email": "webcam@example.com",
            "webcam_consent": True,
            "screen_consent": True,
            "consent_acknowledged": True,
        },
    )
    assert start_resp.status_code == 201
    session_id = start_resp.json()["session_id"]
    token = start_resp.json()["session_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    valid_jpeg = _make_jpeg_bytes()

    # Unauthorized upload rejected
    no_auth_upload = client.post(
        "/api/sessions/snapshot",
        files={"image": ("snap.jpg", valid_jpeg, "image/jpeg")},
    )
    assert no_auth_upload.status_code == 401

    # Invalid MIME type rejected (415)
    bad_mime = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        files={"image": ("snap.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert bad_mime.status_code == 415

    # Spoofed MIME with non-JPEG content rejected (400)
    spoofed_jpeg = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        files={"image": ("fake.jpg", b"not-a-real-jpeg", "image/jpeg")},
    )
    assert spoofed_jpeg.status_code == 400

    # Empty file rejected (400)
    empty_upload = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        files={"image": ("empty.jpg", b"", "image/jpeg")},
    )
    assert empty_upload.status_code == 400

    # Oversized file rejected (413)
    oversized = b"\xff\xd8\xff\xe0" + (b"0" * 60000)
    too_large = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        files={"image": ("big.jpg", oversized, "image/jpeg")},
    )
    assert too_large.status_code == 413

    # Valid JPEG upload succeeds and stores privately on disk (not Base64 in DB)
    snap_uuid_1 = "snap-uuid-001"
    upload_1 = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        data={"snapshot_uuid": snap_uuid_1, "captured_at": utc_now().isoformat()},
        files={"image": ("frame1.jpg", valid_jpeg, "image/jpeg")},
    )
    assert upload_1.status_code == 200
    up1_data = upload_1.json()
    assert up1_data["duplicate"] is False
    assert up1_data["file_size"] == len(valid_jpeg)
    snap_id_1 = up1_data["id"]

    # Duplicate upload with same snapshot_uuid is idempotent and does not create duplicate rows
    dup_upload = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        data={"snapshot_uuid": snap_uuid_1},
        files={"image": ("frame1.jpg", valid_jpeg, "image/jpeg")},
    )
    assert dup_upload.status_code == 200
    assert dup_upload.json()["duplicate"] is True
    assert dup_upload.json()["id"] == snap_id_1

    # Second distinct snapshot
    upload_2 = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        data={"snapshot_uuid": "snap-uuid-002"},
        files={"image": ("frame2.jpg", _make_jpeg_bytes((15, 23, 42)), "image/jpeg")},
    )
    assert upload_2.status_code == 200
    snap_id_2 = upload_2.json()["id"]

    # Record camera disconnection integrity event
    cam_evt = client.post(
        "/api/sessions/events",
        headers=auth_headers,
        json={
            "events": [
                {
                    "event_uuid": "cam-disc-1",
                    "event_type": "camera_disconnected",
                    "event_timestamp": utc_now().isoformat(),
                    "metadata": {"track_label": "Integrated Camera"},
                }
            ]
        },
    )
    assert cam_evt.status_code == 200

    # Private directory must NOT be exposed publicly
    public_probe = client.get(f"/captured_images/{session_id}/{snap_uuid_1}.jpg")
    assert public_probe.status_code == 404

    # Reviewer image endpoint requires X-Reviewer-Key
    unauth_img = client.get(f"/api/reviewer/sessions/{session_id}/snapshots/{snap_id_1}")
    assert unauth_img.status_code == 401
    wrong_key_img = client.get(
        f"/api/reviewer/sessions/{session_id}/snapshots/{snap_id_1}",
        headers={"X-Reviewer-Key": "wrong-key"},
    )
    assert wrong_key_img.status_code == 403

    # Authorized reviewer retrieves chronological snapshots and streams JPEG image
    detail_resp = client.get(f"/api/reviewer/sessions/{session_id}", headers=REVIEWER_HEADERS)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["webcam_snapshots"]) == 2
    assert [s["id"] for s in detail["webcam_snapshots"]] == [snap_id_1, snap_id_2]
    assert any(f["code"] == "CAMERA_ISSUE" for f in detail["flags"])

    auth_img = client.get(
        detail["webcam_snapshots"][0]["image_url"],
        headers=REVIEWER_HEADERS,
    )
    assert auth_img.status_code == 200
    assert auth_img.headers["content-type"].startswith("image/jpeg")
    assert auth_img.content == valid_jpeg

    # Missing snapshot ID returns 404
    missing_id_resp = client.get(
        f"/api/reviewer/sessions/{session_id}/snapshots/999999",
        headers=REVIEWER_HEADERS,
    )
    assert missing_id_resp.status_code == 404

    # Missing file on disk returns 404 gracefully
    snap_row = db_session.query(WebcamSnapshot).filter(WebcamSnapshot.id == snap_id_2).first()
    disk_file = get_settings().captured_images_dir / snap_row.file_path
    assert disk_file.exists()
    disk_file.unlink()
    missing_disk_resp = client.get(
        f"/api/reviewer/sessions/{session_id}/snapshots/{snap_id_2}",
        headers=REVIEWER_HEADERS,
    )
    assert missing_disk_resp.status_code == 404

    # Finalize session and confirm snapshot uploads return 409 afterwards
    sub_resp = client.post(
        "/api/sessions/submit",
        headers=auth_headers,
        json={"code": "def two_sum(nums, target): return [0, 1]", "language": "python"},
    )
    assert sub_resp.status_code == 200

    post_submit_upload = client.post(
        "/api/sessions/snapshot",
        headers=auth_headers,
        files={"image": ("late.jpg", valid_jpeg, "image/jpeg")},
    )
    assert post_submit_upload.status_code == 409


def test_reviewer_manual_session_scoring(client):
    start_resp = client.post(
        "/api/sessions/start",
        json={
            "name": "Scored Candidate",
            "email": "scored@example.com",
            "consent_acknowledged": True,
        },
    )
    assert start_resp.status_code == 201
    session_id = start_resp.json()["session_id"]

    # Unauthorized & invalid range checks
    assert (
        client.patch(
            f"/api/reviewer/sessions/{session_id}/score",
            json={"score": 90},
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"/api/reviewer/sessions/{session_id}/score",
            headers={"X-Reviewer-Key": "wrong"},
            json={"score": 90},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/reviewer/sessions/{session_id}/score",
            headers=REVIEWER_HEADERS,
            json={"score": 105},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/reviewer/sessions/{session_id}/score",
            headers=REVIEWER_HEADERS,
            json={"score": -1},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/reviewer/sessions/missing-id/score",
            headers=REVIEWER_HEADERS,
            json={"score": 80},
        ).status_code
        == 404
    )

    # Valid score save
    save_resp = client.patch(
        f"/api/reviewer/sessions/{session_id}/score",
        headers=REVIEWER_HEADERS,
        json={"score": 87.5},
    )
    assert save_resp.status_code == 200
    assert save_resp.json() == {"session_id": session_id, "score": 87.5}

    # Reflected in roster and audit detail
    roster = client.get("/api/reviewer/sessions", headers=REVIEWER_HEADERS).json()
    assert roster[0]["score"] == 87.5
    detail = client.get(
        f"/api/reviewer/sessions/{session_id}",
        headers=REVIEWER_HEADERS,
    ).json()
    assert detail["score"] == 87.5

    # Clear score back to null
    clear_resp = client.patch(
        f"/api/reviewer/sessions/{session_id}/score",
        headers=REVIEWER_HEADERS,
        json={"score": None},
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["score"] is None


def test_random_question_persists_across_refresh_and_reviewer_audit(client, monkeypatch):
    from app import question_bank

    pool = list(question_bank.QUESTION_BANK)
    call_index = {"i": 0}

    def deterministic_cycle():
        q = pool[call_index["i"] % len(pool)]
        call_index["i"] += 1
        return q

    monkeypatch.setattr("app.services.session_service.pick_random_question", deterministic_cycle)

    s1 = client.post(
        "/api/sessions/start",
        json={"name": "Cand 1", "email": "c1@example.com", "consent_acknowledged": True},
    ).json()
    s2 = client.post(
        "/api/sessions/start",
        json={"name": "Cand 2", "email": "c2@example.com", "consent_acknowledged": True},
    ).json()

    assert s1["question"]["id"] != s2["question"]["id"]

    # Refreshing via /current preserves the exact assigned question for session 2
    current_s2 = client.get(
        "/api/sessions/current",
        headers={"Authorization": f"Bearer {s2['session_token']}"},
    ).json()
    assert current_s2["question"]["id"] == s2["question"]["id"]

    # Reviewer audit & roster reflect assigned question
    detail_s2 = client.get(
        f"/api/reviewer/sessions/{s2['session_id']}",
        headers=REVIEWER_HEADERS,
    ).json()
    assert detail_s2["question"]["id"] == s2["question"]["id"]

    roster = client.get("/api/reviewer/sessions", headers=REVIEWER_HEADERS).json()
    titles_by_id = {row["session_id"]: row["question_title"] for row in roster}
    assert titles_by_id[s1["session_id"]] == s1["question"]["title"]
    assert titles_by_id[s2["session_id"]] == s2["question"]["title"]
