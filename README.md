# ProctorCode — Proctored Assessment Web Application

A timed coding assessment platform MVP where candidates solve a programming challenge within an authoritative **15-minute** server-enforced window while client-side proctoring telemetry (tab switches, clipboard paste sizes, and real webcam JPEG snapshots every 30 seconds) is queued, deduplicated, and audited by reviewers.

---
## Walk Through Artifact

[Google Drive – View Artifact](https://drive.google.com/file/d/1jIe_TxjEQP6r4da__t79BP4uaVCepQwO/view?usp=sharing)

## Features

- **Candidate Onboarding & Validation**: Mandatory name, email format validation, and explicit dual consent (disclosing live webcam monitoring + 30-second periodic JPEG snapshot capture, plus screen/activity monitoring) prior to session initialization.
- **Authoritative 15-Minute Workspace**:
  - Randomly assigns one problem per session from a curated 15-question bank ([question_bank.py](file:///c:/My%20projects/Assessment/backend/app/question_bank.py): *Two Sum*, *Valid Parentheses*, *Best Time to Buy and Sell Stock*, *Maximum Subarray*, *Contains Duplicate*, *Valid Anagram*, *Valid Palindrome*, *Binary Search*, *Move Zeroes*, *Climbing Stairs*, *Missing Number*, *Longest Substring Without Repeating Characters*, *Product of Array Except Self*, *Group Anagrams*, *Merge Intervals*), persisted on the session across refreshes and shown in reviewer audits.
  - Monaco Editor (`@monaco-editor/react`) supporting **Python**, **C++**, and **JavaScript** with per-language local draft persistence.
  - Countdown timer (`MM:SS`) synchronized with server `expires_at` and anchored to monotonic `performance.now()` to prevent local clock tampering.
  - Automatic editor locking and auto-submission at `00:00`.
- **Real Webcam Capture & Integrity Telemetry**:
  - Requests camera permission via `navigator.mediaDevices.getUserMedia()` only after explicit consent and session initialization.
  - Displays a live webcam preview in the workspace and captures real JPEG frames every 30 seconds via HTML `<video>` + `<canvas>.toBlob('image/jpeg')`.
  - Uploads frames via `multipart/form-data` to `POST /api/sessions/snapshot` with UUID-based duplicate prevention and exponential backoff retries; stores files in a private backend `captured_images/{session_id}/` directory (never Base64 in MySQL, never publicly exposed) with configurable `IMAGE_RETENTION_DAYS`.
  - Logs `camera_permission_denied`, `camera_disconnected`, and `camera_capture_failed` as integrity events; stops all camera tracks and timers on submit, expiry, or workspace exit.
  - Deduplicated tab/window focus tracking (`integrity_blur`, `integrity_focus`) and editor paste length monitoring (`clipboard_paste`, never storing clipboard text).
  - Persistent `localStorage` telemetry queue with exponential backoff retries and UUID deduplication.
- **Submission Lifecycle & Recovery**:
  - One-time final submission per session enforced via DB unique constraint and HTTP `409 Conflict` on duplicate submissions.
  - Authoritative server-side expiry classification (`Submitted` vs `Expired`) and offline pending-submission recovery.
- **Reviewer Dashboard**:
  - Protected via `X-Reviewer-Key` authentication.
  - **Candidate Roster**: Status filtering (`In-Progress`, `Submitted`, `Expired`), refresh, flag counts, loading/empty/error states.
  - **Session Audit**: Candidate metadata, syntax-highlighted submitted code, chronological **Webcam Snapshots** gallery (fetched via authenticated reviewer endpoint), chronological event timeline, fallback warnings for incomplete telemetry, and automated integrity flags (`HIGH tab-switch activity`, `LARGE PASTE`, `TELEMETRY INCOMPLETE`, `LATE SUBMISSION`, `CAMERA INTEGRITY ISSUE`).

---

## Architecture

```
Assessment/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, lifespan schema init
│   │   ├── config.py            # Environment-driven Settings
│   │   ├── database.py          # SQLAlchemy engine & session dependency
│   │   ├── models.py            # ORM models (candidates, sessions, integrity_events, submissions, webcam_snapshots)
│   │   ├── schemas.py           # Pydantic v2 validation schemas
│   │   ├── security.py          # Python-JOSE JWT & SHA-256 token hashing, reviewer auth
│   │   ├── routers/
│   │   │   ├── sessions.py      # /api/sessions/* candidate endpoints (incl. multipart snapshot)
│   │   │   └── reviewer.py      # /api/reviewer/* reviewer endpoints (incl. protected image stream)
│   │   └── services/
│   │       ├── session_service.py
│   │       ├── telemetry_service.py
│   │       ├── snapshot_service.py
│   │       ├── submission_service.py
│   │       └── flag_service.py
│   ├── captured_images/         # Private disk storage per session_id (never mounted publicly)
│   ├── tests/
│   │   ├── conftest.py          # Isolated SQLite in-memory test fixtures
│   │   ├── test_unit.py
│   │   └── test_integration.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/          # Navbar, StatusBadge, QuestionPanel, HeartbeatPreview, CodeViewer
│   │   ├── constants/           # Problem statement & starter templates
│   │   ├── hooks/               # useCountdown, useTelemetry
│   │   ├── pages/               # Onboarding, AssessmentWorkspace, ReviewerRoster, ReviewerAudit
│   │   ├── services/            # Axios API client, localStorage helpers, TelemetryQueue
│   │   └── styles/global.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── README.md
├── TEST_CASES.md
└── BUG_LOG.md
```

---

## Technology Stack & Rationale

| Layer | Technology | Rationale |
|---|---|---|
| Frontend UI | React + Vite (JavaScript) | Fast local builds, clean component isolation, and lightweight SPA routing. |
| Routing | React Router | Declarative routes for candidate onboarding, workspace, and reviewer pages. |
| Code Editor | `@monaco-editor/react` | Production-grade multi-language editing and read-only syntax highlighting in audit view. |
| HTTP Client | Axios | Consistent headers, timeouts, and structured HTTP error status handling (`401`, `409`, `422`). |
| Styling | Plain CSS | Zero external UI framework overhead; predictable, minimal white-and-orange design system. |
| Backend API | Python + FastAPI | High-performance ASGI API with automatic OpenAPI docs and strict Pydantic v2 validation. |
| Auth | Python-JOSE + SHA-256 | Signed JWT session tokens whose hashes (never plaintext) are persisted in MySQL. |
| Database | MySQL + SQLAlchemy 2.0 | Relational integrity with foreign keys, JSON event metadata, and unique submission constraints. |
| Testing | Pytest + HTTPX (`TestClient`) | Fast unit and end-to-end API testing against an isolated test database. |

---

## Database Schema

1. **`candidates`**
   - `id` (INT, PK, AI)
   - `name` (VARCHAR(255), NOT NULL)
   - `email` (VARCHAR(255), UNIQUE, INDEX, NOT NULL)
   - `created_at` (DATETIME, NOT NULL)
2. **`sessions`**
   - `id` (CHAR(36) UUID, PK)
   - `candidate_id` (INT, FK -> `candidates.id`, NOT NULL)
   - `session_token_hash` (VARCHAR(64), UNIQUE, NOT NULL)
   - `started_at` (DATETIME, NOT NULL)
   - `expires_at` (DATETIME, NOT NULL)
   - `submitted_at` (DATETIME, NULL)
   - `status` (VARCHAR(32), NOT NULL — `In-Progress` | `Submitted` | `Expired`)
   - `consent_acknowledged` (BOOLEAN, NOT NULL)
   - `score` (FLOAT, NULL)
3. **`integrity_events`**
   - `id` (INT, PK, AI)
   - `event_uuid` (VARCHAR(64), NOT NULL)
   - `session_id` (CHAR(36), FK -> `sessions.id`, NOT NULL)
   - `event_type` (VARCHAR(64), NOT NULL)
   - `event_timestamp` (DATETIME, NOT NULL)
   - `metadata` (JSON, NOT NULL)
   - Unique Constraint: `(session_id, event_uuid)`
4. **`submissions`**
   - `id` (INT, PK, AI)
   - `session_id` (CHAR(36), FK -> `sessions.id`, UNIQUE, NOT NULL)
   - `code` (TEXT, NOT NULL)
   - `language` (VARCHAR(32), NOT NULL)
   - `submitted_at` (DATETIME, NOT NULL)
5. **`webcam_snapshots`**
   - `id` (INT, PK, AI)
   - `snapshot_uuid` (VARCHAR(64), NOT NULL)
   - `session_id` (CHAR(36), FK -> `sessions.id`, NOT NULL)
   - `file_path` (VARCHAR(512), NOT NULL — relative path under private `captured_images/`, never Base64)
   - `mime_type` (VARCHAR(64), NOT NULL — `image/jpeg`)
   - `file_size` (INT, NOT NULL)
   - `captured_at` (DATETIME, NULL)
   - `created_at` (DATETIME, NOT NULL)
   - Unique Constraint: `(session_id, snapshot_uuid)`

---

## API Endpoint Documentation

### Health
- `GET /api/health` — Returns `{"status": "ok"}`.

### Candidate Endpoints
- `POST /api/sessions/start`
  - **Body**: `{ "name": string, "email": string, "consent_acknowledged": true, "webcam_consent": true, "screen_consent": true }`
  - **Response (`201`)**: `session_id`, `session_token`, `candidate`, `started_at`, `expires_at`, `duration_seconds` (`900`), `remaining_seconds`, `status`, `server_time`.
- `GET /api/sessions/current` *(Header: `Authorization: Bearer <session_token>`)*
  - **Response (`200`)**: Authoritative session timing, `remaining_seconds`, `is_expired`, `status`, and `submission` (if finalized).
- `POST /api/sessions/events` *(Header: `Authorization: Bearer <session_token>`)*
  - **Body**: `{ "events": [{ "event_uuid": string, "event_type": "integrity_blur"|"integrity_focus"|"clipboard_paste"|"snapshot"|"camera_permission_denied"|"camera_disconnected"|"camera_capture_failed", "event_timestamp": ISO8601, "metadata": object }] }`
  - **Response (`200`)**: `{ "accepted": int, "duplicates_ignored": int, "rejected": [...] }`. Returns `422` if all events in batch are invalid, `409` if session is already finalized.
- `POST /api/sessions/snapshot` *(Header: `Authorization: Bearer <session_token>`, `multipart/form-data`)*
  - **Form Fields**: `image` (JPEG file, validated MIME + magic bytes + size limit), optional `snapshot_uuid`, optional `captured_at`.
  - **Response (`200`)**: `{ "id", "snapshot_uuid", "session_id", "mime_type", "file_size", "captured_at", "created_at", "duplicate" }`.
  - **Errors**: `401` invalid token, `403` consent missing, `409` finalized session, `413` oversized file, `415` non-JPEG MIME, `400` empty or invalid JPEG bytes.
- `POST /api/sessions/submit` *(Header: `Authorization: Bearer <session_token>`)*
  - **Body**: `{ "code": string, "language": "python"|"cpp"|"javascript", "is_auto_submit": bool }`
  - **Response (`200`)**: Finalized `status` (`Submitted` or `Expired`), `submitted_at`, `late_submission`, `submission`.
  - **Errors**: `409 Conflict` if already submitted/finalized.

### Reviewer Endpoints *(Header: `X-Reviewer-Key: <REVIEWER_API_KEY>`)*
- `GET /api/reviewer/questions`
  - **Response (`200`)**: List of all 15 questions in the assessment question bank.
- `GET /api/reviewer/sessions?status=In-Progress|Submitted|Expired`
  - **Response (`200`)**: List of session summaries with `flagged_event_count`, `flags`, `status`, `score`.
- `GET /api/reviewer/sessions/{session_id}`
  - **Response (`200`)**: Full candidate record, session metadata, submitted code, chronological event list, chronological `webcam_snapshots`, `flags`, and `telemetry_summary`.
- `GET /api/reviewer/sessions/{session_id}/snapshots/{snapshot_id}`
  - **Response (`200`)**: Streams private `image/jpeg` file with `Cache-Control: private, no-store` (`401`/`403` if unauthorized, `404` if snapshot or disk file missing).
- `PATCH /api/reviewer/sessions/{session_id}/score`
  - **Body**: `{ "score": float | null }` (`0.0` to `100.0`, or `null` to clear).
  - **Response (`200`)**: `{ "session_id": string, "score": float | null }`.

---

## Installation & MySQL Configuration

### 1. Create MySQL Database
Connect to your local MySQL 8+ server and create the schema:
```sql
CREATE DATABASE IF NOT EXISTS proctored_assessment
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 2. Configure Backend Environment
```powershell
cd backend
Copy-Item .env.example .env
```
Edit `backend/.env` with your MySQL credentials, a strong `JWT_SECRET_KEY`, and a `REVIEWER_API_KEY`.

### 3. Backend Setup & Startup
```powershell
cd backend
python -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. Frontend Setup & Startup
```powershell
cd frontend
npm install
npm run dev
```
The frontend runs at `http://localhost:5173` and proxies `/api/*` requests to `http://127.0.0.1:8000`.

---

## Test Execution Commands

### Backend Unit & Integration Tests (Pytest + HTTPX)
Tests use an isolated in-memory SQLite database and never modify production MySQL data:
```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v
```

### Frontend Production Build Check
```powershell
cd frontend
npm run build
```

---

## Documentation & Walkthrough Artifacts

- [WALKTHROUGH.md](file:///c:/My%20projects/Assessment/WALKTHROUGH.md) — Visual markdown guide covering the candidate assessment flow, reviewer audit dashboard, architecture diagrams, and 2-minute demo script.
- [TEST_CASES.md](file:///c:/My%20projects/Assessment/TEST_CASES.md) — Exploratory and automated QA test matrix.
- [BUG_LOG.md](file:///c:/My%20projects/Assessment/BUG_LOG.md) — Root-cause analysis and mitigations for bugs and edge cases discovered during development.

---

## Known Limitations

- **No Code Execution Sandbox**: Submissions are stored and syntax-highlighted for human review; automatic test-case grading (`score`) is out of scope for this MVP (`score` remains nullable).
- **In-Memory Snapshot Retry Queue**: Telemetry events persist in `localStorage`, while pending JPEG blobs during temporary network outages are queued in browser memory (up to 20 frames) and cleared on page reload/session termination rather than persisted into IndexedDB.
- **Browser Camera Hardware Dependency**: Real `getUserMedia()` capture requires a connected camera and HTTPS or `localhost` secure context; automated backend tests use synthetic in-memory JPEG payloads via `TestClient`, while live camera hardware permission/disconnection prompts require manual browser testing.
- **Single-Key Reviewer Auth**: Reviewer endpoints use a shared `X-Reviewer-Key` header rather than per-reviewer user accounts/RBAC.

---

## AI Usage Disclosure

AI assistance was used during development to scaffold the project structure, implement FastAPI services/routers and React components, draft Pytest unit/integration tests, and prepare documentation (`README.md`, `TEST_CASES.md`, `BUG_LOG.md`). All generated code, test cases, and configurations were reviewed and verified with automated test and build runs.
