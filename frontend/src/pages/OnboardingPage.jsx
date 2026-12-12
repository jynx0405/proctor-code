import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Navbar from '../components/Navbar';
import { startSession } from '../services/api';
import {
  clearActiveSession,
  loadActiveSession,
  saveActiveSession,
} from '../services/sessionStorageService';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function requestFullscreenSafely() {
  const el = document.documentElement;
  if (el && typeof el.requestFullscreen === 'function' && !document.fullscreenElement) {
    el.requestFullscreen().catch(() => {});
  }
}

function exitFullscreenSafely() {
  if (document.fullscreenElement && typeof document.exitFullscreen === 'function') {
    document.exitFullscreen().catch(() => {});
  }
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const existingSession = loadActiveSession();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [webcamConsent, setWebcamConsent] = useState(false);
  const [screenConsent, setScreenConsent] = useState(false);
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const validate = () => {
    const nextErrors = {};
    if (!name.trim()) {
      nextErrors.name = 'Candidate full name is required.';
    }
    if (!email.trim()) {
      nextErrors.email = 'Candidate email address is required.';
    } else if (!EMAIL_REGEX.test(email.trim())) {
      nextErrors.email = 'Please enter a valid email address.';
    }
    if (!webcamConsent) {
      nextErrors.webcamConsent = 'Webcam monitoring consent is required.';
    }
    if (!screenConsent) {
      nextErrors.screenConsent = 'Screen and activity monitoring consent is required.';
    }
    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setApiError('');

    if (!validate()) {
      return;
    }

    // Request fullscreen synchronously within the user click gesture
    requestFullscreenSafely();

    setSubmitting(true);
    try {
      const data = await startSession({
        name: name.trim(),
        email: email.trim().toLowerCase(),
        webcam_consent: true,
        screen_consent: true,
        consent_acknowledged: true,
      });

      saveActiveSession(data);
      navigate('/assessment');
    } catch (error) {
      exitFullscreenSafely();
      const detail = error?.response?.data?.detail;
      setApiError(
        typeof detail === 'string'
          ? detail
          : 'Unable to start assessment session. Verify the backend server is running.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleDiscardPrevious = () => {
    clearActiveSession();
    window.location.reload();
  };

  return (
    <>
      <Navbar />
      <main className="onboarding-wrapper">
        <div className="panel onboarding-card">
          <h1 style={{ margin: 0, fontSize: '24px' }}>Timed Coding Assessment</h1>
          <p className="onboarding-subtitle">
            Complete one programming challenge in 15 minutes. Review the proctoring
            conditions and verify your details before beginning.
          </p>

          {existingSession && existingSession.session_token && (
            <div className="alert alert-info" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
              <span>
                Active session found for{' '}
                <strong>{existingSession.candidate?.name || 'Candidate'}</strong>.
              </span>
              <div style={{ display: 'flex', gap: '8px' }}>
                <Link
                  to="/assessment"
                  className="btn btn-secondary btn-sm"
                  onClick={requestFullscreenSafely}
                >
                  Resume Session
                </Link>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={handleDiscardPrevious}
                >
                  Clear
                </button>
              </div>
            </div>
          )}

          <div className="rules-summary">
            <div className="rule-chip">
              <strong>15:00 Limit</strong>
              Auto-submits when timer hits zero
            </div>
            <div className="rule-chip">
              <strong>1 Problem</strong>
              Python, C++, or JavaScript
            </div>
            <div className="rule-chip">
              <strong>Proctored</strong>
              Focus, paste length &amp; 30s webcam
            </div>
          </div>

          {apiError && <div className="alert alert-error">{apiError}</div>}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label className="form-label" htmlFor="candidate-name">
                Full Name *
              </label>
              <input
                id="candidate-name"
                type="text"
                className={`form-input ${errors.name ? 'invalid' : ''}`}
                placeholder="e.g., Priya Sharma"
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  if (errors.name) setErrors((prev) => ({ ...prev, name: '' }));
                }}
              />
              {errors.name && <div className="field-error">{errors.name}</div>}
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="candidate-email">
                Email Address *
              </label>
              <input
                id="candidate-email"
                type="email"
                className={`form-input ${errors.email ? 'invalid' : ''}`}
                placeholder="e.g., priya.sharma@example.com"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (errors.email) setErrors((prev) => ({ ...prev, email: '' }));
                }}
              />
              {errors.email && <div className="field-error">{errors.email}</div>}
            </div>

            <div className="consent-box">
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={webcamConsent}
                  onChange={(e) => {
                    setWebcamConsent(e.target.checked);
                    if (errors.webcamConsent) {
                      setErrors((prev) => ({ ...prev, webcamConsent: '' }));
                    }
                  }}
                />
                <span>
                  <strong>Webcam Monitoring Consent (30-Second Snapshots)</strong>
                  <span className="checkbox-hint">
                    I consent to enabling my webcam during the assessment. A live
                    preview will be shown in the workspace, and one JPEG snapshot will
                    be captured every 30 seconds for reviewer audit. Camera access is
                    only requested after starting the session.
                  </span>
                </span>
              </label>
              {errors.webcamConsent && (
                <div className="field-error">{errors.webcamConsent}</div>
              )}
            </div>

            <div className="consent-box">
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={screenConsent}
                  onChange={(e) => {
                    setScreenConsent(e.target.checked);
                    if (errors.screenConsent) {
                      setErrors((prev) => ({ ...prev, screenConsent: '' }));
                    }
                  }}
                />
                <span>
                  <strong>Screen &amp; Workspace Activity Consent</strong>
                  <span className="checkbox-hint">
                    I consent to recording browser tab/window switches and clipboard paste
                    character counts (raw clipboard contents are never stored).
                  </span>
                </span>
              </label>
              {errors.screenConsent && (
                <div className="field-error">{errors.screenConsent}</div>
              )}
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: '100%', marginTop: '8px' }}
              disabled={submitting}
            >
              {submitting ? 'Initializing Assessment...' : 'Start Assessment'}
            </button>
          </form>
        </div>
      </main>
    </>
  );
}
