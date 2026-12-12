const ACTIVE_SESSION_KEY = 'proctorcode_active_session';
const DRAFT_PREFIX = 'proctorcode_draft_';
const PENDING_SUBMISSION_PREFIX = 'proctorcode_pending_submission_';
const REVIEWER_KEY_STORAGE = 'proctorcode_reviewer_key';

export function saveActiveSession(sessionData) {
  localStorage.setItem(ACTIVE_SESSION_KEY, JSON.stringify(sessionData));
}

export function loadActiveSession() {
  try {
    const raw = localStorage.getItem(ACTIVE_SESSION_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function clearActiveSession() {
  localStorage.removeItem(ACTIVE_SESSION_KEY);
}

export function saveCodeDraft(sessionId, language, draftsByLanguage) {
  if (!sessionId) return;
  try {
    localStorage.setItem(
      `${DRAFT_PREFIX}${sessionId}`,
      JSON.stringify({ language, draftsByLanguage })
    );
  } catch {
    // Ignore storage quota errors safely
  }
}

export function loadCodeDraft(sessionId) {
  if (!sessionId) return null;
  try {
    const raw = localStorage.getItem(`${DRAFT_PREFIX}${sessionId}`);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function savePendingSubmission(sessionId, submissionPayload) {
  if (!sessionId) return;
  localStorage.setItem(
    `${PENDING_SUBMISSION_PREFIX}${sessionId}`,
    JSON.stringify(submissionPayload)
  );
}

export function loadPendingSubmission(sessionId) {
  if (!sessionId) return null;
  try {
    const raw = localStorage.getItem(`${PENDING_SUBMISSION_PREFIX}${sessionId}`);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function clearPendingSubmission(sessionId) {
  if (!sessionId) return;
  localStorage.removeItem(`${PENDING_SUBMISSION_PREFIX}${sessionId}`);
}

export function saveReviewerKey(key) {
  sessionStorage.setItem(REVIEWER_KEY_STORAGE, key);
}

export function loadReviewerKey() {
  return sessionStorage.getItem(REVIEWER_KEY_STORAGE) || '';
}

export function clearReviewerKey() {
  sessionStorage.removeItem(REVIEWER_KEY_STORAGE);
}
