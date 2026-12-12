"""Pydantic request and response schemas for sessions, telemetry, submissions, and reviewer views."""

import math
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

ALLOWED_LANGUAGES = ("python", "cpp", "javascript")
ALLOWED_EVENT_TYPES = (
    "integrity_blur",
    "integrity_focus",
    "clipboard_paste",
    "snapshot",
    "camera_permission_denied",
    "camera_disconnected",
    "camera_capture_failed",
)
ALLOWED_STATUSES = ("In-Progress", "Submitted", "Expired")


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    created_at: datetime


class SessionStartRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    consent_acknowledged: bool
    webcam_consent: bool | None = None
    screen_consent: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Candidate name cannot be empty.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @model_validator(mode="after")
    def validate_consents(self) -> "SessionStartRequest":
        if not self.consent_acknowledged:
            raise ValueError("Monitoring consent must be acknowledged to start.")
        if self.webcam_consent is False or self.screen_consent is False:
            raise ValueError("Both webcam and screen monitoring consents are required.")
        return self


class QuestionExampleOut(BaseModel):
    input: str
    output: str
    explanation: str | None = None


class QuestionOut(BaseModel):
    id: str
    title: str
    difficulty: str
    time_limit_minutes: int
    prompt: str
    description: list[str]
    examples: list[QuestionExampleOut]
    constraints: list[str]
    starter_templates: dict[str, str]


class SessionStartResponse(BaseModel):
    session_id: str
    session_token: str
    candidate: CandidateOut
    started_at: datetime
    expires_at: datetime
    duration_seconds: int
    remaining_seconds: int
    status: str
    consent_acknowledged: bool = True
    server_time: datetime
    question: QuestionOut


class SubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    language: str
    submitted_at: datetime


class SessionCurrentResponse(BaseModel):
    session_id: str
    candidate: CandidateOut
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    duration_seconds: int
    remaining_seconds: int
    is_expired: bool
    status: str
    consent_acknowledged: bool = True
    server_time: datetime
    question: QuestionOut
    submission: SubmissionOut | None = None


class TelemetryEventIn(BaseModel):
    event_uuid: str = Field(..., min_length=1, max_length=64)
    event_type: Literal[
        "integrity_blur",
        "integrity_focus",
        "clipboard_paste",
        "snapshot",
        "camera_permission_denied",
        "camera_disconnected",
        "camera_capture_failed",
    ]
    event_timestamp: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_uuid")
    @classmethod
    def validate_uuid(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("event_uuid must not be empty.")
        return cleaned

    @model_validator(mode="after")
    def sanitize_metadata(self) -> "TelemetryEventIn":
        meta = dict(self.metadata or {})
        if self.event_type == "clipboard_paste":
            # Never store raw clipboard text/content even if a client passes it
            for forbidden in ("text", "content", "clipboard", "raw_text", "pasted_text"):
                meta.pop(forbidden, None)
            char_count = meta.get("char_count", 0)
            if not isinstance(char_count, int) or isinstance(char_count, bool) or char_count < 0:
                raise ValueError("clipboard_paste metadata.char_count must be a non-negative integer.")
            meta["char_count"] = char_count
        self.metadata = meta
        return self


class TelemetryBatchRequest(BaseModel):
    session_token: str | None = None
    events: list[dict[str, Any]] = Field(..., min_length=1, max_length=200)


class TelemetryRejectedItem(BaseModel):
    index: int
    event_uuid: str | None = None
    reason: str


class TelemetryBatchResponse(BaseModel):
    accepted: int
    duplicates_ignored: int
    rejected: list[TelemetryRejectedItem]


class SubmissionRequest(BaseModel):
    session_token: str | None = None
    code: str = Field(..., max_length=200000)
    language: Literal["python", "cpp", "javascript"]
    is_auto_submit: bool = False


class SubmissionResponse(BaseModel):
    session_id: str
    status: str
    submitted_at: datetime
    expires_at: datetime
    late_submission: bool
    message: str
    submission: SubmissionOut


class IntegrityEventOut(BaseModel):
    id: int
    event_uuid: str
    event_type: str
    event_timestamp: datetime
    metadata: dict[str, Any]


class FlagItem(BaseModel):
    code: str
    severity: Literal["warning", "high", "info"]
    title: str
    description: str


class WebcamSnapshotOut(BaseModel):
    id: int
    snapshot_uuid: str
    mime_type: str
    file_size: int
    captured_at: datetime | None = None
    created_at: datetime
    image_url: str


class SnapshotUploadResponse(BaseModel):
    id: int
    snapshot_uuid: str
    session_id: str
    mime_type: str
    file_size: int
    captured_at: datetime | None = None
    created_at: datetime
    duplicate: bool = False


class TelemetrySummary(BaseModel):
    total_events: int
    tab_switches: int
    focus_returns: int
    paste_events: int
    large_pastes: int
    snapshots: int
    webcam_snapshots: int = 0
    camera_issues: int = 0
    malformed_events: int
    telemetry_missing: bool


class ReviewerSessionSummary(BaseModel):
    session_id: str
    candidate_name: str
    candidate_email: str
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    status: str
    question_id: str | None = None
    question_title: str | None = None
    flagged_event_count: int
    flags: list[FlagItem]
    score: float | None = None


class ReviewerSessionDetail(BaseModel):
    session_id: str
    candidate: CandidateOut
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    status: str
    consent_acknowledged: bool
    question: QuestionOut | None = None
    score: float | None = None
    submission: SubmissionOut | None = None
    events: list[IntegrityEventOut]
    webcam_snapshots: list[WebcamSnapshotOut] = Field(default_factory=list)
    flags: list[FlagItem]
    telemetry_summary: TelemetrySummary


class ReviewerScoreUpdate(BaseModel):
    score: float | None = Field(..., ge=0.0, le=100.0)

    @field_validator("score")
    @classmethod
    def validate_finite_score(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Score must be a finite number.")
        return round(value, 2) if value is not None else None


class ReviewerScoreResponse(BaseModel):
    session_id: str
    score: float | None = None
