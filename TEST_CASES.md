# Manual & Exploratory Test Matrix (`TEST_CASES.md`)

> **Verification Legend**
> - **Verified (Automated)**: Covered and passed in `pytest` (`backend/tests/`) or `vite build`.
> - **Pending Manual Verification**: Requires interactive browser + live MySQL verification.

---

## 1. Functional Testing (Mandatory Use Cases)

| ID | Category | Scenario / Steps | Expected Result | Status |
|---|---|---|---|---|
| TC-01 | UC-01 Onboarding | Submit onboarding with valid name, email, and both consent checkboxes checked. | `POST /api/sessions/start` returns `201`, session token stored, navigates to `/assessment` with `15:00` countdown. | Verified (Automated + Live Browser/MySQL) |
| TC-02 | UC-01 Validation | Leave name empty, enter malformed email (`abc@`), or uncheck either consent checkbox. | Inline validation error displayed; `POST /api/sessions/start` is NOT called. | API Verified (Automated); UI Pending Manual Verification |
| TC-03 | UC-02 Tab Switch | Switch browser tabs or Alt+Tab away and return 4+ times rapidly. | Each genuine blur/focus transition emits one `integrity_blur` / `integrity_focus` without duplicate burst events or queue crashes; timeline remains chronological. | Verified (Automated + Live Browser/MySQL) |
| TC-04 | UC-03 Paste | Copy 120 chars of code and paste into Monaco editor. | `clipboard_paste` recorded with `char_count: 120`; raw clipboard text is NOT stored in metadata or DB. | Verified (Automated API + Manual Browser Test) |
| TC-05 | UC-03 Empty Paste | Trigger paste in Monaco editor with empty or inaccessible clipboard. | Handled safely with `char_count: 0`, no uncaught JS exceptions. | API Verified (Automated); Editor Capture Pending Manual Verification |
| TC-06 | UC-04 Hard Expiry | Wait until countdown reaches `00:00` (or test expired session). | Editor locks immediately (`readOnly: true`), auto-submit triggers, session finalized as `Expired` if past server `expires_at`. | Verified (Automated + Live Browser/MySQL) |
| TC-07 | UC-05 Double Submit | Click Submit twice rapidly or resend `POST /api/sessions/submit`. | First request succeeds (`200`); second request blocked on UI and returns HTTP `409 Conflict` on backend. | Backend `409` Verified (Automated); UI Lock Pending Manual Verification |
| TC-08 | UC-06 Reviewer Audit | Open `/reviewer`, enter `REVIEWER_API_KEY`, filter by status, click View Details. | Roster renders status badge & flag count; Audit view renders candidate info, syntax-highlighted code, chronological events, and flags. | Backend Endpoints Verified (Automated); UI Pending Manual Verification |

---

## 2. Security & Input Validation

| ID | Category | Scenario / Steps | Expected Result | Status |
|---|---|---|---|---|
| TC-09 | Token Hashing | Inspect `sessions.session_token_hash` in DB after `/start`. | SHA-256 hash stored instead of raw JWT token. | Verified (Automated) |
| TC-10 | Tampered Token | Send modified JWT in `Authorization: Bearer ...` to `/current`, `/events`, `/submit`. | Returns HTTP `401 Unauthorized`. | Verified (Automated) |
| TC-11 | Reviewer Auth | Call `GET /api/reviewer/sessions` without header or with wrong `X-Reviewer-Key`. | Missing header -> `401`; wrong key -> `403`. | Verified (Automated) |
| TC-12 | Malformed Telemetry | Send invalid `event_type`, negative `char_count`, or mixed valid/invalid batch to `/events`. | All-invalid batch -> `422`; mixed batch persists valid events and returns rejected details gracefully. | Verified (Automated) |

---

## 3. Resilience, Network Failures & Edge Cases

| ID | Category | Scenario / Steps | Expected Result | Status |
|---|---|---|---|---|
| TC-13 | Browser Refresh | Refresh browser mid-assessment (`F5`). | Workspace calls `/api/sessions/current`, restores remaining time from server `expires_at`, and restores code draft from `localStorage`. | Backend `/current` Verified (Automated); Browser Refresh Pending Manual Verification |
| TC-14 | Clock Manipulation | Move OS system clock backward by 1 hour while workspace is open. | Countdown continues decreasing using `performance.now()` anchor; backend still enforces authoritative `expires_at`. | Backend Enforcement Verified (Automated); OS Clock Test Pending Manual Verification |
| TC-15 | Offline Telemetry | Disconnect network in DevTools, switch tabs, then reconnect. | Monitoring badge shows `Offline Queue (N pending)`; events persist in `localStorage` and flush automatically on `online`. | Pending Manual Verification |
| TC-16 | Offline Submission | Disconnect network, click Submit (or let timer expire), then reconnect. | Editor locks, amber "Submission Pending Confirmation" banner displays (no false success), submission retries and succeeds when back online. | Pending Manual Verification |
| TC-17 | Duplicate Event IDs | Replay identical `event_uuid` within a batch or across retries. | Backend ignores duplicate and increments `duplicates_ignored` without DB error. | Verified (Automated) |
| TC-18 | Missing Telemetry | Submit session via API with 0 telemetry events, or inspect event with `null` metadata. | Reviewer audit does not crash; displays `TELEMETRY INCOMPLETE` flag and fallback warning banner. | Verified (Automated) |
| TC-19 | MySQL Persistence | Run backend against local MySQL 8 and verify schema & cascade/foreign keys. | All 5 tables (`candidates`, `sessions`, `integrity_events`, `submissions`, `webcam_snapshots`) created and queried cleanly via PyMySQL. | Verified (Live Local MySQL) |
| TC-20 | Real Webcam Consent & Permission | Check onboarding does NOT trigger camera prompt; grant permission on workspace entry. | Live `<video>` preview starts only after consent; JPEG frames upload every 30s to `/api/sessions/snapshot`. | Verified (Automated + Live Browser/MySQL) |
| TC-21 | Webcam Upload Validation & Security | Upload non-JPEG (`image/png`), spoofed JPEG, empty file, oversized file, unauthenticated request, or probe `/captured_images/...`. | Rejects invalid MIME (`415`), spoofed/empty (`400`), oversized (`413`), unauthenticated (`401`/`403`), and public static path (`404`). | Verified (Automated + Live MySQL) |
| TC-22 | Camera Denial / Disconnect / Cleanup | Deny webcam permission or unplug/stop camera mid-session; then submit/expire/leave. | Records `camera_permission_denied` / `camera_disconnected` integrity events and `CAMERA_ISSUE` flag; stops tracks on exit/submit. | Backend Flagging Verified (Automated); Browser Hardware Prompt Pending Manual Verification |
| TC-23 | Reviewer Snapshot Inspection & Missing File | Open Reviewer Audit with `X-Reviewer-Key`; verify snapshots order and behavior when disk file is missing. | Snapshots render chronologically via authenticated blob fetch; missing disk file returns `404` and card shows fallback message. | Verified (Automated + Live MySQL); UI Gallery Pending Manual Verification |
| TC-24 | Random Question Bank | Start multiple sessions and refresh mid-session. | Random question assigned from 15-problem bank, persisted across `/current` refresh and shown in Reviewer Roster/Audit. | Backend Verified (Automated); UI Pending Manual Verification |
| TC-25 | Manual Reviewer Scoring | Save a `0–100` score (and clear back to `null`) in Reviewer Audit. | Score persists in MySQL and displays in both Roster and Audit views; out-of-range values return `422`. | Backend Verified (Automated); UI Pending Manual Verification |
| TC-26 | Automatic Fullscreen Mode | Click Start Assessment; press `Esc` mid-test; submit assessment. | Enters fullscreen on start, shows **Enter Fullscreen** banner if exited, and exits fullscreen on submission. | Pending Manual Verification |
