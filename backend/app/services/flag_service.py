"""Integrity flag aggregation rules and defensive telemetry summarization."""

from datetime import datetime

from app.models import (
    AssessmentSession,
    IntegrityEvent,
    WebcamSnapshot,
    ensure_utc,
    utc_now,
)
from app.schemas import FlagItem, TelemetrySummary

TAB_SWITCH_THRESHOLD = 3
LARGE_PASTE_CHAR_THRESHOLD = 100
SNAPSHOT_MISSING_GRACE_SECONDS = 60
CAMERA_ISSUE_EVENTS = (
    "camera_permission_denied",
    "camera_disconnected",
    "camera_capture_failed",
)


def _safe_non_negative_int(value: object) -> tuple[int, bool]:
    """Parse an integer safely without throwing on malformed metadata."""
    if isinstance(value, bool):
        return 0, False
    if isinstance(value, int) and value >= 0:
        return value, True
    if isinstance(value, str):
        try:
            parsed = int(value)
            if parsed >= 0:
                return parsed, True
        except ValueError:
            return 0, False
    return 0, False


def evaluate_session_flags(
    session: AssessmentSession,
    events: list[IntegrityEvent],
    now: datetime | None = None,
    webcam_snapshots: list[WebcamSnapshot] | None = None,
) -> tuple[list[FlagItem], TelemetrySummary]:
    """Compute integrity flags and defensive summary counts for a session."""
    current_time = ensure_utc(now) if now is not None else utc_now()
    started_at = ensure_utc(session.started_at)
    expires_at = ensure_utc(session.expires_at)
    submitted_at = ensure_utc(session.submitted_at)

    snapshot_rows = (
        webcam_snapshots
        if webcam_snapshots is not None
        else (getattr(session, "snapshots", None) or [])
    )
    webcam_snapshot_count = len(snapshot_rows)

    effective_status = session.status
    if effective_status == "In-Progress" and current_time > expires_at:
        effective_status = "Expired"

    end_reference = submitted_at or min(current_time, expires_at)
    elapsed_seconds = max(0.0, (end_reference - started_at).total_seconds())

    tab_switches = 0
    focus_returns = 0
    paste_events = 0
    large_pastes = 0
    max_paste_chars = 0
    snapshots = 0
    camera_issues = 0
    camera_issue_types: set[str] = set()
    malformed_events = 0

    for event in events:
        event_malformed = False
        meta = event.event_metadata
        if not isinstance(meta, dict):
            event_malformed = True
            meta = {}

        if event.event_type == "integrity_blur":
            tab_switches += 1
        elif event.event_type == "integrity_focus":
            focus_returns += 1
        elif event.event_type == "clipboard_paste":
            paste_events += 1
            char_count, valid = _safe_non_negative_int(meta.get("char_count"))
            if not valid:
                event_malformed = True
            else:
                if char_count > max_paste_chars:
                    max_paste_chars = char_count
                if char_count > LARGE_PASTE_CHAR_THRESHOLD:
                    large_pastes += 1
        elif event.event_type == "snapshot":
            snapshots += 1
        elif event.event_type in CAMERA_ISSUE_EVENTS:
            camera_issues += 1
            camera_issue_types.add(event.event_type)
        else:
            event_malformed = True

        if event_malformed:
            malformed_events += 1

    total_events = len(events)
    total_snapshots = snapshots + webcam_snapshot_count
    flags: list[FlagItem] = []

    # Rule 1: More than three tab switches
    if tab_switches > TAB_SWITCH_THRESHOLD:
        flags.append(
            FlagItem(
                code="HIGH_TAB_SWITCH",
                severity="high",
                title="HIGH tab-switch activity",
                description=(
                    f"{tab_switches} tab/window focus-loss events detected "
                    f"(threshold: > {TAB_SWITCH_THRESHOLD})."
                ),
            )
        )

    # Rule 2: Any paste event exceeding 100 characters
    if large_pastes > 0:
        flags.append(
            FlagItem(
                code="LARGE_PASTE",
                severity="high",
                title="LARGE PASTE",
                description=(
                    f"{large_pastes} clipboard paste event(s) exceeded "
                    f"{LARGE_PASTE_CHAR_THRESHOLD} characters "
                    f"(largest: {max_paste_chars} chars)."
                ),
            )
        )

    # Rule 3: Missing or malformed telemetry
    missing_finalized_telemetry = (
        effective_status in ("Submitted", "Expired")
        and total_events == 0
        and webcam_snapshot_count == 0
    )
    missing_heartbeat = (
        elapsed_seconds >= SNAPSHOT_MISSING_GRACE_SECONDS and total_snapshots == 0
    )
    telemetry_missing = (
        missing_finalized_telemetry or missing_heartbeat or malformed_events > 0
    )

    if telemetry_missing:
        reasons = []
        if total_events == 0 and webcam_snapshot_count == 0:
            reasons.append("no telemetry events or webcam snapshots recorded")
        elif missing_heartbeat:
            reasons.append("no webcam snapshots recorded after 60s")
        if malformed_events > 0:
            reasons.append(f"{malformed_events} malformed event payload(s)")
        flags.append(
            FlagItem(
                code="TELEMETRY_INCOMPLETE",
                severity="warning",
                title="TELEMETRY INCOMPLETE",
                description="Telemetry gap detected: " + "; ".join(reasons) + ".",
            )
        )

    # Rule 4: Submission after expiry
    if submitted_at is not None and submitted_at > expires_at:
        delay_seconds = int((submitted_at - expires_at).total_seconds())
        flags.append(
            FlagItem(
                code="LATE_SUBMISSION",
                severity="warning",
                title="LATE SUBMISSION",
                description=(
                    f"Submission arrived {delay_seconds}s after the authoritative "
                    "server expiration timestamp."
                ),
            )
        )

    # Camera integrity disruptions (denied permission, disconnected, capture failed)
    if camera_issues > 0:
        flags.append(
            FlagItem(
                code="CAMERA_ISSUE",
                severity="warning",
                title="CAMERA INTEGRITY ISSUE",
                description=(
                    f"{camera_issues} camera issue event(s) recorded: "
                    + ", ".join(sorted(camera_issue_types))
                    + "."
                ),
            )
        )

    summary = TelemetrySummary(
        total_events=total_events,
        tab_switches=tab_switches,
        focus_returns=focus_returns,
        paste_events=paste_events,
        large_pastes=large_pastes,
        snapshots=snapshots,
        webcam_snapshots=webcam_snapshot_count,
        camera_issues=camera_issues,
        malformed_events=malformed_events,
        telemetry_missing=telemetry_missing,
    )
    return flags, summary
