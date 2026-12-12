import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Editor from '@monaco-editor/react';
import HeartbeatPreview from '../components/HeartbeatPreview';
import QuestionPanel from '../components/QuestionPanel';
import StatusBadge from '../components/StatusBadge';
import { LANGUAGE_OPTIONS, STARTER_TEMPLATES } from '../constants/problem';
import { useCountdown } from '../hooks/useCountdown';
import { useTelemetry } from '../hooks/useTelemetry';
import { fetchCurrentSession, submitAssessment } from '../services/api';
import {
  clearActiveSession,
  clearPendingSubmission,
  loadActiveSession,
  loadCodeDraft,
  loadPendingSubmission,
  saveActiveSession,
  saveCodeDraft,
  savePendingSubmission,
} from '../services/sessionStorageService';

function withTimeout(promise, ms) {
  return Promise.race([
    promise,
    new Promise((resolve) => setTimeout(resolve, ms)),
  ]);
}

export default function AssessmentWorkspacePage() {
  const navigate = useNavigate();

  const [session, setSession] = useState(() => loadActiveSession());
  const [loadingSession, setLoadingSession] = useState(true);
  const [syncError, setSyncError] = useState('');

  const [language, setLanguage] = useState('python');
  const [draftsByLanguage, setDraftsByLanguage] = useState(() => ({
    ...STARTER_TEMPLATES,
    ...(session?.question?.starter_templates || {}),
  }));
  const [isLocked, setIsLocked] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [finalResult, setFinalResult] = useState(null);
  const [pendingRecovery, setPendingRecovery] = useState(null);
  const [submitError, setSubmitError] = useState('');
  const [isFullscreen, setIsFullscreen] = useState(() =>
    Boolean(typeof document !== 'undefined' && document.fullscreenElement)
  );

  const submittingRef = useRef(false);
  const languageRef = useRef(language);
  const draftsRef = useRef(draftsByLanguage);

  useEffect(() => {
    languageRef.current = language;
  }, [language]);

  useEffect(() => {
    draftsRef.current = draftsByLanguage;
  }, [draftsByLanguage]);

  const sessionId = session?.session_id || '';
  const sessionToken = session?.session_token || '';
  const isFinalized = Boolean(finalResult);

  const performSubmission = useCallback(
    async ({ code, lang, isAutoSubmit }) => {
      if (!sessionToken || !sessionId) return;
      if (submittingRef.current) return;

      submittingRef.current = true;
      setSubmitting(true);
      setIsLocked(true);
      setSubmitError('');

      try {
        await withTimeout(flushBeforeSubmitRef.current?.(), 1500);
      } catch {
        // Proceed with submission even if telemetry flush fails offline
      }

      const payload = {
        code,
        language: lang,
        is_auto_submit: isAutoSubmit,
      };

      try {
        const result = await submitAssessment(sessionToken, payload);
        clearPendingSubmission(sessionId);
        setPendingRecovery(null);
        setFinalResult(result);
        stopTelemetryRef.current?.();
      } catch (error) {
        const httpStatus = error?.response?.status;
        if (httpStatus === 409) {
          // Session already finalized on server: fetch authoritative final state
          try {
            const current = await fetchCurrentSession(sessionToken);
            clearPendingSubmission(sessionId);
            setPendingRecovery(null);
            setFinalResult({
              session_id: current.session_id,
              status: current.status,
              submitted_at: current.submitted_at,
              expires_at: current.expires_at,
              late_submission:
                current.submitted_at &&
                Date.parse(current.submitted_at) > Date.parse(current.expires_at),
              message: 'Session was already finalized on the server.',
              submission: current.submission,
            });
            stopTelemetryRef.current?.();
          } catch {
            setSubmitError(
              'This assessment session has already been finalized.'
            );
          }
        } else if (httpStatus === 401) {
          setSubmitError('Session authentication failed. Please re-open onboarding.');
        } else {
          // Network disconnection or server outage: preserve locally and retry automatically
          const pendingRecord = {
            ...payload,
            session_id: sessionId,
            queued_at: new Date().toISOString(),
          };
          savePendingSubmission(sessionId, pendingRecord);
          setPendingRecovery(pendingRecord);
          setSubmitError(
            'Connectivity lost while submitting. Your code is locked and preserved locally; automatic submission retry is active.'
          );
        }
      } finally {
        submittingRef.current = false;
        setSubmitting(false);
      }
    },
    [sessionId, sessionToken]
  );

  const handleAutoSubmit = useCallback(() => {
    setIsLocked(true);
    const currentLang = languageRef.current;
    const currentCode = draftsRef.current[currentLang] ?? '';
    performSubmission({
      code: currentCode,
      lang: currentLang,
      isAutoSubmit: true,
    });
  }, [performSubmission]);

  const {
    queueStatus,
    videoRef,
    cameraStatus,
    cameraMessage,
    snapshotUploadState,
    snapshotCount,
    attachEditorListeners,
    flushBeforeSubmit,
    stopTelemetry,
  } = useTelemetry({
    sessionId,
    sessionToken,
    active: Boolean(sessionId && sessionToken && !loadingSession && !isFinalized && !isLocked),
    consentAcknowledged: Boolean(session?.consent_acknowledged),
  });

  const flushBeforeSubmitRef = useRef(flushBeforeSubmit);
  const stopTelemetryRef = useRef(stopTelemetry);
  useEffect(() => {
    flushBeforeSubmitRef.current = flushBeforeSubmit;
    stopTelemetryRef.current = stopTelemetry;
  }, [flushBeforeSubmit, stopTelemetry]);

  const { formattedTime, isUrgent } = useCountdown({
    expiresAtIso: session?.expires_at,
    serverTimeIso: session?.server_time,
    enabled: Boolean(session && !loadingSession && !isFinalized && !pendingRecovery),
    onExpire: handleAutoSubmit,
  });

  // Restore session, drafts, and pending offline submission on mount/refresh
  useEffect(() => {
    if (!sessionToken || !sessionId) {
      navigate('/', { replace: true });
      return;
    }

    const baseTemplates = {
      ...STARTER_TEMPLATES,
      ...(session?.question?.starter_templates || {}),
    };

    const savedDraft = loadCodeDraft(sessionId);
    if (savedDraft) {
      if (savedDraft.language) {
        setLanguage(savedDraft.language);
        languageRef.current = savedDraft.language;
      }
      if (savedDraft.draftsByLanguage) {
        const merged = { ...baseTemplates, ...savedDraft.draftsByLanguage };
        setDraftsByLanguage(merged);
        draftsRef.current = merged;
      }
    }

    const existingPending = loadPendingSubmission(sessionId);
    if (existingPending) {
      setPendingRecovery(existingPending);
      setIsLocked(true);
    }

    let cancelled = false;
    (async () => {
      try {
        const current = await fetchCurrentSession(sessionToken);
        if (cancelled) return;

        const updatedSession = {
          ...session,
          ...current,
          session_token: sessionToken,
        };
        setSession(updatedSession);
        saveActiveSession(updatedSession);

        const serverTemplates = {
          ...STARTER_TEMPLATES,
          ...(current.question?.starter_templates || {}),
        };
        if (!savedDraft?.draftsByLanguage && !current.submission) {
          setDraftsByLanguage(serverTemplates);
          draftsRef.current = serverTemplates;
        }

        if (current.submission) {
          clearPendingSubmission(sessionId);
          setPendingRecovery(null);
          setIsLocked(true);
          setLanguage(current.submission.language);
          setDraftsByLanguage((prev) => ({
            ...prev,
            [current.submission.language]: current.submission.code,
          }));
          setFinalResult({
            session_id: current.session_id,
            status: current.status,
            submitted_at: current.submitted_at,
            expires_at: current.expires_at,
            late_submission:
              current.submitted_at &&
              Date.parse(current.submitted_at) > Date.parse(current.expires_at),
            message:
              current.status === 'Expired'
                ? 'Assessment time expired. Final submission recorded.'
                : 'Assessment already submitted.',
            submission: current.submission,
          });
        } else if (current.is_expired) {
          setIsLocked(true);
          if (!existingPending) {
            const langToSubmit = savedDraft?.language || 'python';
            const codeToSubmit =
              savedDraft?.draftsByLanguage?.[langToSubmit] ??
              serverTemplates[langToSubmit];
            performSubmission({
              code: codeToSubmit,
              lang: langToSubmit,
              isAutoSubmit: true,
            });
          }
        }
      } catch (error) {
        if (cancelled) return;
        const httpStatus = error?.response?.status;
        if (httpStatus === 401) {
          clearActiveSession();
          navigate('/', { replace: true });
          return;
        }
        setSyncError(
          'Unable to reach backend to sync timer. Using last verified server expiry timestamp.'
        );
      } finally {
        if (!cancelled) {
          setLoadingSession(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, sessionToken]);

  // Automatic retry loop for offline pending submission recovery
  useEffect(() => {
    if (!pendingRecovery || isFinalized) return undefined;

    const retry = () => {
      if (!submittingRef.current) {
        performSubmission({
          code: pendingRecovery.code,
          lang: pendingRecovery.language,
          isAutoSubmit: Boolean(pendingRecovery.is_auto_submit),
        });
      }
    };

    window.addEventListener('online', retry);
    const intervalId = setInterval(retry, 5000);

    return () => {
      window.removeEventListener('online', retry);
      clearInterval(intervalId);
    };
  }, [pendingRecovery, isFinalized, performSubmission]);

  const handleCodeChange = (newValue) => {
    if (isLocked || isFinalized) return;
    const updatedCode = newValue ?? '';
    const nextDrafts = {
      ...draftsByLanguage,
      [language]: updatedCode,
    };
    setDraftsByLanguage(nextDrafts);
    saveCodeDraft(sessionId, language, nextDrafts);
  };

  const handleLanguageChange = (event) => {
    if (isLocked || isFinalized) return;
    const nextLang = event.target.value;
    setLanguage(nextLang);
    saveCodeDraft(sessionId, nextLang, draftsByLanguage);
  };

  const handleManualSubmit = () => {
    if (isLocked || isFinalized || submittingRef.current) return;
    performSubmission({
      code: draftsByLanguage[language] ?? '',
      lang: language,
      isAutoSubmit: false,
    });
  };

  const handleStartNewSession = () => {
    if (document.fullscreenElement && typeof document.exitFullscreen === 'function') {
      document.exitFullscreen().catch(() => {});
    }
    clearActiveSession();
    navigate('/');
  };

  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () => {
      document.removeEventListener('fullscreenchange', handleFullscreenChange);
    };
  }, []);

  useEffect(() => {
    if (isFinalized && document.fullscreenElement && typeof document.exitFullscreen === 'function') {
      document.exitFullscreen().catch(() => {});
    }
  }, [isFinalized]);

  const handleEnterFullscreen = () => {
    const el = document.documentElement;
    if (el && typeof el.requestFullscreen === 'function' && !document.fullscreenElement) {
      el.requestFullscreen().catch(() => {});
    }
  };

  if (!session) {
    return null;
  }

  const currentCode = draftsByLanguage[language] ?? '';
  const monacoLanguage =
    LANGUAGE_OPTIONS.find((opt) => opt.value === language)?.monacoLang || 'python';

  return (
    <div className="workspace-shell">
      <header className="workspace-header">
        <div className="workspace-meta">
          <div className="brand">
            <span className="brand-mark">P</span>
            <span>ProctorCode</span>
          </div>
          <div className="candidate-pill">
            <strong>{session.candidate?.name}</strong> ({session.candidate?.email})
          </div>
          <span className="badge badge-neutral mono" title={sessionId}>
            Session: {sessionId.slice(0, 8)}
          </span>
        </div>

        <div className="workspace-controls">
          <div
            className={`monitoring-pill ${
              queueStatus.syncState === 'offline' ? 'offline' : ''
            }`}
            title="Proctoring telemetry sync status"
          >
            <span className="status-dot" />
            {isFinalized
              ? 'Proctoring Closed'
              : queueStatus.syncState === 'offline'
              ? `Offline Queue (${queueStatus.pendingCount} pending)`
              : queueStatus.syncState === 'syncing'
              ? `Syncing Telemetry (${queueStatus.pendingCount})`
              : 'Monitoring Active'}
          </div>

          <div
            className={`timer-box mono ${isUrgent ? 'urgent' : ''}`}
            aria-live="polite"
            title="Authoritative server-synchronized remaining time"
          >
            <span>Time Left:</span>
            <span>{formattedTime}</span>
          </div>

          {!isFinalized ? (
            <button
              type="button"
              className="btn btn-primary"
              disabled={isLocked || submitting || loadingSession}
              onClick={handleManualSubmit}
            >
              {submitting ? 'Submitting...' : 'Submit Assessment'}
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleStartNewSession}
            >
              Exit to Onboarding
            </button>
          )}
        </div>
      </header>

      <div style={{ padding: '12px 20px 0' }}>
        {!isFullscreen && !isFinalized && !isLocked && !loadingSession && (
          <div
            className="alert alert-info"
            style={{
              marginBottom: '10px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
              flexWrap: 'wrap',
            }}
          >
            <span>
              Assessment mode works best in fullscreen. Click to return to fullscreen
              if you exited or refreshed.
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleEnterFullscreen}
            >
              Enter Fullscreen
            </button>
          </div>
        )}

        {syncError && !isFinalized && (
          <div className="alert alert-warning" style={{ marginBottom: '10px' }}>
            {syncError}
          </div>
        )}

        {pendingRecovery && !isFinalized && (
          <div className="alert alert-warning" style={{ marginBottom: '10px' }}>
            <strong>Submission Pending Confirmation:</strong> {submitError || 'Retrying submission automatically when connectivity returns.'}
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              style={{ marginLeft: '12px' }}
              disabled={submitting}
              onClick={() =>
                performSubmission({
                  code: pendingRecovery.code,
                  lang: pendingRecovery.language,
                  isAutoSubmit: Boolean(pendingRecovery.is_auto_submit),
                })
              }
            >
              Retry Now
            </button>
          </div>
        )}

        {submitError && !pendingRecovery && (
          <div className="alert alert-error" style={{ marginBottom: '10px' }}>
            {submitError}
          </div>
        )}

        {finalResult && (
          <div
            className={`alert ${
              finalResult.status === 'Expired' ? 'alert-warning' : 'alert-success'
            }`}
            style={{
              marginBottom: '10px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
              flexWrap: 'wrap',
            }}
          >
            <div>
              <StatusBadge status={finalResult.status} />{' '}
              <strong style={{ marginLeft: '8px' }}>{finalResult.message}</strong>{' '}
              <span className="mono" style={{ fontSize: '12px', marginLeft: '6px' }}>
                Submitted at {new Date(finalResult.submitted_at).toLocaleTimeString()}
              </span>
            </div>
            <Link to="/reviewer" className="btn btn-secondary btn-sm">
              Open Reviewer Dashboard
            </Link>
          </div>
        )}
      </div>

      <main className="workspace-main">
        <div className="question-column">
          <QuestionPanel question={session?.question} />
          <HeartbeatPreview
            videoRef={videoRef}
            cameraStatus={cameraStatus}
            cameraMessage={cameraMessage}
            snapshotCount={snapshotCount}
            snapshotUploadState={snapshotUploadState}
          />
        </div>

        <section className="panel editor-column" aria-label="Code Editor Workspace">
          <div className="editor-toolbar">
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <label
                htmlFor="language-select"
                style={{ fontSize: '13px', fontWeight: 600 }}
              >
                Language:
              </label>
              <select
                id="language-select"
                className="form-select"
                style={{ width: '160px', padding: '6px 10px' }}
                value={language}
                disabled={isLocked || isFinalized}
                onChange={handleLanguageChange}
              >
                {LANGUAGE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
              {isLocked || isFinalized
                ? 'Editor locked (submission finalized)'
                : 'Draft auto-saved locally'}
            </div>
          </div>

          <div className="editor-container">
            <Editor
              height="100%"
              language={monacoLanguage}
              value={currentCode}
              onChange={handleCodeChange}
              onMount={(editor) => attachEditorListeners(editor)}
              theme="vs"
              options={{
                readOnly: isLocked || isFinalized || loadingSession,
                minimap: { enabled: false },
                fontSize: 14,
                tabSize: 4,
                automaticLayout: true,
                scrollBeyondLastLine: false,
                wordWrap: 'on',
              }}
            />
          </div>
        </section>
      </main>
    </div>
  );
}
