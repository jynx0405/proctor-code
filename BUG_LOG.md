# Bug & Edge-Case Log (`BUG_LOG.md`)

This log documents genuine bugs and edge cases encountered during implementation and automated testing of the Proctored Assessment MVP.

---

## BUG-01: Double-Counting Malformed Telemetry Events in Flag Aggregation

- **Bug Description**: During unit testing of `evaluate_session_flags` in `backend/app/services/flag_service.py`, a single `clipboard_paste` event with `event_metadata=None` was counted as `malformed_events == 2` instead of `1`.
- **Steps to Reproduce**:
  1. Construct an `IntegrityEvent` with `event_type="clipboard_paste"` and `event_metadata=None`.
  2. Pass it to `evaluate_session_flags()`.
  3. Inspect `summary.malformed_events`.
- **Root Cause**: The loop checked `if not isinstance(meta, dict): malformed_events += 1` and fell through into `elif event.event_type == "clipboard_paste":`, where `meta.get("char_count")` returned `None` and incremented `malformed_events += 1` a second time for the same event.
 - **Fix**: Replaced direct counter increments inside the loop with a per-event boolean `event_malformed = False` and incremented `malformed_events += 1` once at the end of each iteration if `event_malformed` is `True`.
- **Verification Performed**: Verified via `.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v` (`test_flag_aggregation_rules_and_malformed_safety` passed).

---

## BUG-02: Windows File-Lock `PermissionError` During Pytest Teardown

- **Bug Description**: When running `pytest` on Windows with a file-backed SQLite test database (`test_assessment.db`), every test passed its assertions but errored in fixture teardown with `PermissionError: [WinError 32] The process cannot access the file because it is being used by another process`.
- **Steps to Reproduce**:
  1. Configure `DATABASE_URL` to a file-based SQLite path in `conftest.py`.
  2. Run `pytest backend/tests -v` on Windows.
  3. Observe `TEST_DB_PATH.unlink()` failing at teardown.
- **Root Cause**: Importing `app.main` initialized `app.database.engine` against the SQLite file URL alongside `test_engine`, leaving an open pooled file handle on Windows when `test_engine.dispose()` ran.
 - **Fix**: Switched `conftest.py` to an isolated in-memory SQLite database (`sqlite:///:memory:`) with SQLAlchemy `StaticPool` so `TestClient` and direct `db_session` fixtures share a clean, lock-free in-memory database per test.
- **Verification Performed**: Verified via `.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v` — all 10 unit and integration tests pass with 0 teardown errors.

---

## BUG-03: JWT Expiration Blocking Legitimate Late / Offline-Recovery Submissions

- **Bug Description**: If a JWT session token's `exp` claim were set strictly equal to the 15-minute `expires_at` timestamp, any auto-submission or offline-recovered `POST /api/sessions/submit` request arriving even 1 second after expiry would fail JWT decoding with `401 Unauthorized`, preventing the backend from saving the late submission and marking the session `Expired` + `LATE_SUBMISSION`.
- **Steps to Reproduce**:
  1. Start a session with a 15-minute `expires_at`.
  2. Allow `expires_at` to pass (or simulate network disconnect across expiry).
  3. Attempt `POST /api/sessions/submit` with the session's Bearer token.
- **Root Cause**: Conflating cryptographic token validity (`exp`) with authoritative business deadline (`session.expires_at`).
 - **Fix**: In `backend/app/security.py`, `create_session_token` sets the JWT `exp` claim to `expires_at + 7 days` for audit/recovery authentication, while `backend/app/services/submission_service.py` enforces authoritative timing strictly against `session.expires_at` in the database (`status = "Expired"` and `late_submission = True` when `now > expires_at`, and `409 Conflict` on subsequent attempts).
- **Verification Performed**: Verified via `test_expired_session_and_late_submission_handling` in `backend/tests/test_integration.py` (passed).

---

## BUG-04: Simultaneous `window.blur` and `document.visibilitychange` Event Duplication & Clock Tampering Edge Case

- **Bug Description**: Switching tabs in desktop browsers commonly dispatches both `window.blur` and `document.visibilitychange` (`hidden`) for the exact same focus-loss action, which would double-count tab switches and prematurely trigger the `HIGH tab-switch activity` (`> 3`) flag. Additionally, relying on `Date.now()` for the client countdown allows a candidate to extend the timer by rolling back the OS clock.
- **Steps to Reproduce**:
  1. Open the assessment workspace in a browser and press `Ctrl+Tab` / `Alt+Tab`.
  2. Observe both `blur` and `visibilitychange` listeners firing for a single transition.
- **Root Cause**: Stateless event listeners emit an event per DOM callback rather than tracking focus state transitions; `Date.now()` reads mutable wall-clock time.
 - **Fix**:
  - Added an `isAwayRef` state-transition guard in `frontend/src/hooks/useTelemetry.js` so consecutive blur/hide callbacks emit a single `integrity_blur`, and focus/visible callbacks emit a single `integrity_focus` only when returning from away state.
  - Anchored `useCountdown.js` to `server_time` + monotonic `performance.now()` (`serverAnchorMs + (performance.now() - perfAnchorMs)`), paired with authoritative server-side `expires_at` checks on `/api/sessions/submit`.
- **Verification Performed**: Frontend production bundle compiles cleanly (`npm run build`); interactive multi-browser tab-switch and OS-clock verification is **pending manual verification**.

---

## BUG-05: Monaco Editor Paste Events Missed by DOM-Only `paste` Listener

- **Bug Description**: During live testing in MySQL, two candidate submissions contained pasted-length code (`506` and `1539` characters), yet `0` `clipboard_paste` events were recorded in `integrity_events`, so the `LARGE PASTE` flag was not generated.
- **Steps to Reproduce**:
  1. Start an assessment session in a modern Chromium browser.
  2. Paste >100 characters into Monaco Editor (via `Ctrl+V` with `EditContext` or context-menu Paste).
  3. Submit and inspect `integrity_events` / Reviewer Audit.
- **Root Cause**: Modern `monaco-editor` builds use Chromium's `EditContext` API and/or `navigator.clipboard.readText()` for context-menu paste, which can bypass a raw DOM `paste` listener on `editor.getDomNode()`.
 - **Fix**: Updated `attachEditorListeners` in `frontend/src/hooks/useTelemetry.js` to attach Monaco's official `editor.onDidPaste` listener (computing only `model.getValueInRange(event.range).length` without storing text) as the primary detector, paired with a 60ms-debounced DOM `paste` fallback to handle empty or inaccessible clipboard pastes without double-counting.
- **Verification Performed**: Frontend production build verified (`npm run build`); manual browser verification confirmed `clipboard_paste` event capture and `LARGE PASTE` flag generation in Reviewer Audit.

---

## BUG-06: Axios Default `application/json` Header Breaking `multipart/form-data` Boundary

- **Bug Description**: Our `apiClient` Axios instance in `frontend/src/services/api.js` sets `'Content-Type': 'application/json'` as a default header. Explicitly setting `'Content-Type': 'multipart/form-data'` for `FormData` uploads in Axios 1.x can omit the multipart `boundary=...` parameter, causing FastAPI (`python-multipart`) to fail parsing the uploaded JPEG `UploadFile`.
- **Steps to Reproduce**:
  1. Configure an Axios instance with `headers: { 'Content-Type': 'application/json' }`.
  2. Post a `FormData` payload with `'Content-Type': 'multipart/form-data'`.
- **Root Cause**: Overriding Axios's automatic `FormData` header serialization strips the browser-generated multipart boundary string.
 - **Fix**: Set `'Content-Type': undefined` on the `/api/sessions/snapshot` Axios request so the browser/XHR layer automatically generates the exact `multipart/form-data; boundary=...` header.
- **Verification Performed**: Verified frontend bundle build (`npm run build`) and backend multipart upload validation via Pytest (`test_real_webcam_snapshot_upload_security_and_audit`) and live MySQL `TestClient` round-trip.

---

## BUG-07: Authenticated Reviewer Image Loading Without Exposing `X-Reviewer-Key` in URLs

- **Bug Description**: Standard `<img src="/api/reviewer/sessions/{id}/snapshots/{snap_id}">` tags cannot attach custom `X-Reviewer-Key` HTTP headers, and passing the API key as a query parameter (`?key=...`) would leak credentials in browser history, server access logs, and `Referer` headers.
- **Steps to Reproduce**:
  1. Protect `GET /api/reviewer/sessions/{session_id}/snapshots/{snapshot_id}` with `X-Reviewer-Key` header validation.
  2. Render an unauthenticated `<img>` pointing directly to the URL -> receives `401 Unauthorized`.
- **Root Cause**: Browser image element requests do not automatically include custom authentication headers.
- **Fix**: Created `AuthenticatedSnapshotCard` in `frontend/src/pages/ReviewerAuditPage.jsx` using `fetchReviewerSnapshotBlob()` (Axios `responseType: 'blob'` with `X-Reviewer-Key` header) and `URL.createObjectURL(blob)` with cleanup via `URL.revokeObjectURL` on unmount.
- **Verification Performed**: Backend header enforcement verified via Pytest and live MySQL (`401`/`403` without valid key, `200` with key); UI rendering verified by `vite build` (interactive browser verification pending).
