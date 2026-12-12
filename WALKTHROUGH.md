# ProctorCode — Visual Walkthrough & 2-Minute Demo Guide

This guide walks through the complete **Candidate Assessment Flow** and **Reviewer Audit Dashboard**, including system state transitions, integrity telemetry capture, and a timed 2-minute demonstration script.

---

## 1. End-to-End Architecture & Flow

```mermaid
flowchart LR
    A["Page 1: Onboarding (/)"] -->|"1. Validate & Request Fullscreen"| B["POST /api/sessions/start"]
    B -->|"2. Random Question + JWT + expires_at"| C["Page 2: Workspace (/assessment)"]
    C -->|"3. Tab Blur/Focus + Paste Length"| D["localStorage Telemetry Queue"]
    D -->|"Batch + Retry"| E["POST /api/sessions/events"]
    C -->|"4. 30s Real Webcam JPEG"| F["POST /api/sessions/snapshot"]
    F -->|"Private Disk + MySQL Metadata"| G["backend/captured_images/"]
    C -->|"5. Manual or 00:00 Auto-Submit"| H["POST /api/sessions/submit"]
    I["Reviewer Roster (/reviewer)"] -->|"X-Reviewer-Key"| J["GET /api/reviewer/sessions"]
    I --> K["Session Audit (/reviewer/sessions/:id)"]
    K -->|"Authorized Blob Fetch"| L["GET /api/reviewer/sessions/:id/snapshots/:snapId"]
```

---

## 2. Candidate Flow Walkthrough

### Step 1: Onboarding & Explicit Consent (`/`)
- **UI**: Minimal white card on a light `#f7f8fa` canvas with orange (`#ea580c`) primary actions.
- **Validation**:
  - Submitting with an empty name, malformed email, or unchecked consent shows inline field errors and **does not** initialize a session or request camera access.
  - Both consent checkboxes explicitly disclose:
    1. **Webcam Monitoring (30-Second Snapshots)** — live preview + periodic JPEG frame capture every 30s after starting.
    2. **Screen & Workspace Activity** — tab/window focus transitions and paste character counts (never clipboard text).
- **On Click — *Start Assessment***:
  - Enters browser fullscreen synchronously within the user click gesture.
  - Calls `POST /api/sessions/start`, which picks a random question from the 15-problem bank, creates a MySQL `sessions` row (`expires_at = started_at + 15m`), stores the SHA-256 hash of the JWT, and navigates to `/assessment`.

### Step 2: Timed Assessment Workspace (`/assessment`)

```
+-----------------------------------------------------------------------------------+
| [P] ProctorCode | Priya Sharma (priya@...) | Session: 49481499                    |
|   [● Monitoring Active]   [Time Left: 14:32]   [ Submit Assessment ]              |
+-----------------------------------------------------------------------------------+
| Problem Panel (Left 42%)             | Code Editor Panel (Right 58%)              |
|  - Randomly assigned problem + badge |  - Language: [ Python | C++ | JavaScript ] |
|  - Examples & Constraints            |  - Monaco Editor (auto-saved per language) |
|                                      |                                            |
| Live Webcam Proctoring Card          |                                            |
|  - Mirrored <video> preview          |                                            |
|  - Status badge + uploaded count     |                                            |
+-----------------------------------------------------------------------------------+
```

- **Tamper-Resistant Timer (`useCountdown.js`)**:
  - Anchors server `server_time` to monotonic `performance.now()`. Changing the OS system clock backward cannot extend the countdown.
  - Refreshing (`F5`) calls `GET /api/sessions/current`, restoring the exact assigned question, saved draft code, and remaining server time.
- **Real-Time Integrity Listeners (`useTelemetry.js`)**:
  - **Tab Switching**: State-guarded (`isAwayRef`) `visibilitychange` + `blur`/`focus` listeners record one `integrity_blur` / `integrity_focus` per focus transition.
  - **Paste Detection**: `editor.onDidPaste` + 60ms DOM fallback record `{ char_count }` only — clipboard text is never stored.
  - **Real Webcam Capture**: `navigator.mediaDevices.getUserMedia()` streams into `<video>`, draws frames to `<canvas>` every 30s, encodes via `canvas.toBlob('image/jpeg', 0.82)`, and uploads `multipart/form-data` with a persistent `snapshot_uuid` and exponential backoff retries.
  - **Camera Fault Logging**: Denying permission (`camera_permission_denied`), unplugging (`camera_disconnected`), or capture errors (`camera_capture_failed`) are automatically logged to `integrity_events`.

### Step 3: Submission, Auto-Submit & Offline Recovery
- **Manual Submit**: Synchronous `submittingRef` prevents double-clicks; locks the Monaco editor immediately, stops webcam tracks/timers, flushes pending telemetry/snapshots, exits fullscreen, and finalizes via `POST /api/sessions/submit`.
- **Hard Expiration (`00:00`)**: Countdown reaching `00:00` immediately locks the editor and auto-submits the latest draft.
- **Duplicate Prevention**: Any second submission attempt receives HTTP `409 Conflict`.
- **Offline Recovery**: If offline during submission, the payload stays in `localStorage` with an amber **Submission Pending Confirmation** banner and retries automatically once connectivity returns.

---

## 3. Reviewer Dashboard Walkthrough

### Step 1: Reviewer Authentication & Candidate Roster (`/reviewer`)
- Prompts for `REVIEWER_API_KEY` (stored in `sessionStorage` and sent as `X-Reviewer-Key`).
- Displays a filterable table (**All**, **In-Progress**, **Submitted**, **Expired**) showing:
  - Candidate Name & Email
  - Assigned Question Title
  - Session ID, Status Badge, Started / Submitted Timestamps
  - Aggregated Flag Count & Manual Score (`0–100` or `—`)
  - **View Details** link to `/reviewer/sessions/:sessionId`

### Step 2: Session Audit (`/reviewer/sessions/:sessionId`)
1. **Candidate & Session Metadata + Manual Scoring**:
   - Shows assigned question + difficulty, timing metadata, consent acknowledgement, and an inline **Manual Score (0–100)** form (`PATCH /api/reviewer/sessions/{id}/score`).
2. **Aggregated Integrity Flags**:
   - `HIGH tab-switch activity` (`> 3` `integrity_blur` events)
   - `LARGE PASTE` (`clipboard_paste` with `char_count > 100`)
   - `TELEMETRY INCOMPLETE` (missing telemetry/snapshots or malformed payloads + fallback warning banner)
   - `LATE SUBMISSION` (`submitted_at > expires_at`)
   - `CAMERA INTEGRITY ISSUE` (permission denied, disconnected, or capture failure)
3. **Webcam Snapshots Gallery**:
   - Displays all captured JPEG frames chronologically with timestamps and file sizes.
   - Images are fetched via authenticated Axios blob requests (`X-Reviewer-Key`) from `GET /api/reviewer/sessions/{id}/snapshots/{snapId}` — `captured_images/` is never exposed as a static directory.
4. **Submitted Code & Chronological Event Timeline**:
   - Read-only Monaco syntax-highlighted code viewer alongside the chronological timeline of all integrity events and metadata chips.

---

## 4. Two-Minute Live Demonstration Script

| Time | Action | What to Highlight |
|---|---|---|
| **0:00 – 0:25** | Open `http://localhost:5173`. Click **Start Assessment** empty, then fill details, accept both consents, and click **Start Assessment**. | Mandatory validation, explicit 30s webcam disclosure, automatic fullscreen entry, and random problem assignment from the 15-question bank. |
| **0:25 – 0:55** | Grant webcam permission. Point out live `<video>` preview, `15:00` countdown, and Monaco editor. Switch tabs twice and paste >100 characters of code. | Live webcam capture (`POST /api/sessions/snapshot`), deduplicated tab-switch logging, and paste character-count tracking without storing clipboard content. |
| **0:55 – 1:15** | Press `F5` to refresh, then click **Submit Assessment** (or wait for `00:00` auto-submit). | Server-synced timer & code draft restoration on refresh, immediate editor locking, webcam track shutdown, and fullscreen exit. |
| **1:15 – 2:00** | Open **Reviewer Dashboard** (`/reviewer`), enter `REVIEWER_API_KEY`, filter/open **View Details**, inspect snapshots/timeline, and save a manual score (e.g. `92`). | `X-Reviewer-Key` protection, `LARGE PASTE` flag, authenticated chronological webcam snapshots, syntax-highlighted submission, and persistent manual score. |
