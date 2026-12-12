import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import CodeViewer from '../components/CodeViewer';
import Navbar from '../components/Navbar';
import StatusBadge from '../components/StatusBadge';
import {
  fetchReviewerSessionDetail,
  fetchReviewerSnapshotBlob,
  updateReviewerSessionScore,
} from '../services/api';
import {
  clearReviewerKey,
  loadReviewerKey,
  saveReviewerKey,
} from '../services/sessionStorageService';

function formatTimestamp(value) {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

function renderMetadataEntries(metadata) {
  if (!metadata || typeof metadata !== 'object' || Array.isArray(metadata)) {
    return <span className="meta-chip">No structured metadata</span>;
  }
  const entries = Object.entries(metadata);
  if (entries.length === 0) {
    return <span className="meta-chip">Empty metadata</span>;
  }
  return entries.map(([key, val]) => (
    <span key={key} className="meta-chip mono">
      {key}: {typeof val === 'object' ? JSON.stringify(val) : String(val)}
    </span>
  ));
}

function eventBadgeClass(eventType) {
  switch (eventType) {
    case 'integrity_blur':
      return 'badge-warning';
    case 'integrity_focus':
      return 'badge-in-progress';
    case 'clipboard_paste':
      return 'badge-high';
    case 'snapshot':
      return 'badge-neutral';
    case 'camera_permission_denied':
    case 'camera_disconnected':
    case 'camera_capture_failed':
      return 'badge-high';
    default:
      return 'badge-neutral';
  }
}

function AuthenticatedSnapshotCard({ snapshot, reviewerKey }) {
  const [objectUrl, setObjectUrl] = useState('');
  const [imgError, setImgError] = useState('');

  useEffect(() => {
    let active = true;
    let createdUrl = '';

    (async () => {
      try {
        const blob = await fetchReviewerSnapshotBlob(reviewerKey, snapshot.image_url);
        if (!active) return;
        createdUrl = URL.createObjectURL(blob);
        setObjectUrl(createdUrl);
        setImgError('');
      } catch (err) {
        if (!active) return;
        const status = err?.response?.status;
        setImgError(
          status === 404
            ? 'Snapshot image file missing on server.'
            : 'Unable to load authorized snapshot.'
        );
      }
    })();

    return () => {
      active = false;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [reviewerKey, snapshot.image_url]);

  return (
    <div
      style={{
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-sm)',
        overflow: 'hidden',
        background: 'var(--bg-page)',
      }}
    >
      <div
        style={{
          height: '150px',
          background: '#0f172a',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {imgError ? (
          <span style={{ color: '#fca5a5', fontSize: '12px', padding: '12px', textAlign: 'center' }}>
            {imgError}
          </span>
        ) : objectUrl ? (
          <img
            src={objectUrl}
            alt={`Candidate webcam snapshot at ${formatTimestamp(snapshot.created_at)}`}
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
          />
        ) : (
          <span style={{ color: '#94a3b8', fontSize: '12px' }}>Loading snapshot...</span>
        )}
      </div>
      <div style={{ padding: '10px 12px', fontSize: '12px' }}>
        <div style={{ fontWeight: 600 }}>
          {formatTimestamp(snapshot.created_at)}
        </div>
        <div className="mono" style={{ color: 'var(--text-muted)', marginTop: '2px' }}>
          {(snapshot.file_size / 1024).toFixed(1)} KB &middot; {snapshot.mime_type}
        </div>
      </div>
    </div>
  );
}

export default function ReviewerAuditPage() {
  const { sessionId } = useParams();
  const [reviewerKey, setReviewerKey] = useState(() => loadReviewerKey());
  const [keyInput, setKeyInput] = useState('');
  const [authError, setAuthError] = useState('');

  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [scoreInput, setScoreInput] = useState('');
  const [savingScore, setSavingScore] = useState(false);
  const [scoreMessage, setScoreMessage] = useState('');
  const [scoreError, setScoreError] = useState('');

  const loadDetail = useCallback(
    async (activeKey) => {
      if (!activeKey || !sessionId) return;
      setLoading(true);
      setError('');
      setAuthError('');
      try {
        const data = await fetchReviewerSessionDetail(activeKey, sessionId);
        setDetail(data);
        setScoreInput(
          data.score !== null && data.score !== undefined ? String(data.score) : ''
        );
      } catch (err) {
        const code = err?.response?.status;
        if (code === 401 || code === 403) {
          clearReviewerKey();
          setReviewerKey('');
          setAuthError('Invalid or missing reviewer API key.');
        } else if (code === 404) {
          setError('Assessment session not found.');
        } else {
          setError('Unable to load session audit details.');
        }
      } finally {
        setLoading(false);
      }
    },
    [sessionId]
  );

  useEffect(() => {
    if (reviewerKey) {
      loadDetail(reviewerKey);
    }
  }, [reviewerKey, loadDetail]);

  const handleKeySubmit = (event) => {
    event.preventDefault();
    const trimmed = keyInput.trim();
    if (!trimmed) {
      setAuthError('Please enter your reviewer API key.');
      return;
    }
    saveReviewerKey(trimmed);
    setReviewerKey(trimmed);
    setKeyInput('');
  };

  const handleSaveScore = async (event) => {
    event.preventDefault();
    if (!reviewerKey || !sessionId) return;

    setScoreError('');
    setScoreMessage('');

    const trimmed = scoreInput.trim();
    let numericScore = null;
    if (trimmed !== '') {
      numericScore = Number(trimmed);
      if (Number.isNaN(numericScore) || numericScore < 0 || numericScore > 100) {
        setScoreError('Score must be a number between 0 and 100.');
        return;
      }
    }

    setSavingScore(true);
    try {
      const updated = await updateReviewerSessionScore(
        reviewerKey,
        sessionId,
        numericScore
      );
      setDetail((prev) => (prev ? { ...prev, score: updated.score } : prev));
      setScoreInput(
        updated.score !== null && updated.score !== undefined
          ? String(updated.score)
          : ''
      );
      setScoreMessage(
        updated.score !== null && updated.score !== undefined
          ? `Saved score: ${updated.score} / 100`
          : 'Score cleared.'
      );
    } catch (err) {
      const code = err?.response?.status;
      if (code === 401 || code === 403) {
        clearReviewerKey();
        setReviewerKey('');
        setAuthError('Invalid or missing reviewer API key.');
      } else {
        setScoreError('Unable to save score. Verify input is between 0 and 100.');
      }
    } finally {
      setSavingScore(false);
    }
  };

  const handleClearScore = async () => {
    if (!reviewerKey || !sessionId) return;
    setScoreError('');
    setScoreMessage('');
    setSavingScore(true);
    try {
      const updated = await updateReviewerSessionScore(reviewerKey, sessionId, null);
      setDetail((prev) => (prev ? { ...prev, score: updated.score } : prev));
      setScoreInput('');
      setScoreMessage('Score cleared.');
    } catch {
      setScoreError('Unable to clear score.');
    } finally {
      setSavingScore(false);
    }
  };

  return (
    <>
      <Navbar />
      <main className="page-container">
        <div className="toolbar-row">
          <div>
            <Link to="/reviewer" style={{ fontSize: '13px', fontWeight: 500 }}>
              &larr; Back to Candidate Roster
            </Link>
            <h1 style={{ margin: '6px 0 0', fontSize: '22px' }}>Session Audit</h1>
          </div>
          {reviewerKey && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => loadDetail(reviewerKey)}
              disabled={loading}
            >
              {loading ? 'Refreshing...' : 'Refresh Audit'}
            </button>
          )}
        </div>

        {!reviewerKey ? (
          <div className="panel" style={{ maxWidth: '460px', margin: '40px auto', padding: '24px' }}>
            <h2 style={{ margin: '0 0 8px', fontSize: '18px' }}>Reviewer Authentication</h2>
            <p style={{ margin: '0 0 16px', fontSize: '13.5px', color: 'var(--text-secondary)' }}>
              Enter your <code>REVIEWER_API_KEY</code> to inspect this session.
            </p>
            {authError && <div className="alert alert-error">{authError}</div>}
            <form onSubmit={handleKeySubmit}>
              <div className="form-group">
                <label className="form-label" htmlFor="audit-key-input">
                  Reviewer API Key
                </label>
                <input
                  id="audit-key-input"
                  type="password"
                  className="form-input"
                  value={keyInput}
                  onChange={(e) => setKeyInput(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
                Unlock Audit View
              </button>
            </form>
          </div>
        ) : loading ? (
          <div className="panel empty-state">Loading session audit...</div>
        ) : error ? (
          <div className="alert alert-error">{error}</div>
        ) : detail ? (
          <>
            {detail.telemetry_summary?.telemetry_missing && (
              <div className="alert alert-warning">
                <strong>Telemetry Fallback Warning:</strong> Telemetry for this
                session is missing or incomplete (
                {detail.telemetry_summary.total_events} total event(s),{' '}
                {detail.telemetry_summary.malformed_events} malformed). Review
                submission timing and code carefully.
              </div>
            )}

            <section className="panel" style={{ marginBottom: '18px' }}>
              <div className="panel-header">
                <h2 className="panel-title">Candidate &amp; Session Metadata</h2>
                <StatusBadge status={detail.status} />
              </div>
              <div className="panel-body">
                <div className="meta-grid">
                  <div className="meta-item">
                    <label>Candidate Name</label>
                    <span>{detail.candidate?.name || 'Unknown'}</span>
                  </div>
                  <div className="meta-item">
                    <label>Email</label>
                    <span>{detail.candidate?.email || 'Unknown'}</span>
                  </div>
                  <div className="meta-item">
                    <label>Session ID</label>
                    <span className="mono" style={{ fontSize: '12px' }}>
                      {detail.session_id}
                    </span>
                  </div>
                  <div className="meta-item">
                    <label>Consent Acknowledged</label>
                    <span>{detail.consent_acknowledged ? 'Yes' : 'No'}</span>
                  </div>
                  <div className="meta-item">
                    <label>Started At</label>
                    <span>{formatTimestamp(detail.started_at)}</span>
                  </div>
                  <div className="meta-item">
                    <label>Authoritative Expiry</label>
                    <span>{formatTimestamp(detail.expires_at)}</span>
                  </div>
                  <div className="meta-item">
                    <label>Submitted At</label>
                    <span>{formatTimestamp(detail.submitted_at)}</span>
                  </div>
                  <div className="meta-item">
                    <label>Assigned Question</label>
                    <span>
                      {detail.question?.title || 'Two Sum'}{' '}
                      {detail.question?.difficulty && (
                        <span className="badge badge-neutral" style={{ marginLeft: '6px' }}>
                          {detail.question.difficulty}
                        </span>
                      )}
                    </span>
                  </div>
                  <div className="meta-item">
                    <label>Language</label>
                    <span className="mono">
                      {detail.submission?.language || 'Not submitted'}
                    </span>
                  </div>
                  <div className="meta-item">
                    <label>Reviewer Score</label>
                    <span className="mono">
                      {detail.score !== null && detail.score !== undefined
                        ? `${detail.score} / 100`
                        : 'Not graded'}
                    </span>
                  </div>
                </div>

                <form
                  onSubmit={handleSaveScore}
                  style={{
                    marginTop: '18px',
                    paddingTop: '16px',
                    borderTop: '1px solid var(--border-color)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '10px',
                    flexWrap: 'wrap',
                  }}
                >
                  <label
                    htmlFor="reviewer-score-input"
                    style={{ fontSize: '13px', fontWeight: 600 }}
                  >
                    Manual Score (0–100):
                  </label>
                  <input
                    id="reviewer-score-input"
                    type="number"
                    min="0"
                    max="100"
                    step="0.5"
                    className="form-input mono"
                    style={{ width: '130px', padding: '6px 10px' }}
                    placeholder="e.g. 85"
                    value={scoreInput}
                    onChange={(e) => {
                      setScoreInput(e.target.value);
                      if (scoreError) setScoreError('');
                      if (scoreMessage) setScoreMessage('');
                    }}
                  />
                  <button
                    type="submit"
                    className="btn btn-primary btn-sm"
                    disabled={savingScore}
                  >
                    {savingScore ? 'Saving...' : 'Save Score'}
                  </button>
                  {detail.score !== null && detail.score !== undefined && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={savingScore}
                      onClick={handleClearScore}
                    >
                      Clear
                    </button>
                  )}
                  {scoreMessage && (
                    <span style={{ fontSize: '13px', color: 'var(--success-text)', fontWeight: 500 }}>
                      {scoreMessage}
                    </span>
                  )}
                  {scoreError && (
                    <span style={{ fontSize: '13px', color: 'var(--danger-text)', fontWeight: 500 }}>
                      {scoreError}
                    </span>
                  )}
                </form>
              </div>
            </section>

            <section className="panel" style={{ marginBottom: '18px' }}>
              <div className="panel-header">
                <h2 className="panel-title">Aggregated Integrity Flags</h2>
                <span className="badge badge-neutral">
                  {detail.flags?.length || 0} active flag(s)
                </span>
              </div>
              <div className="panel-body">
                {!detail.flags || detail.flags.length === 0 ? (
                  <div className="alert alert-success" style={{ marginBottom: 0 }}>
                    No integrity flags triggered for this session.
                  </div>
                ) : (
                  <div className="flags-list">
                    {detail.flags.map((flag, idx) => (
                      <div key={`${flag.code}-${idx}`} className={`flag-card ${flag.severity}`}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', marginBottom: '4px' }}>
                          <strong>{flag.title}</strong>
                          <span className={`badge ${flag.severity === 'high' ? 'badge-high' : 'badge-warning'}`}>
                            {flag.code}
                          </span>
                        </div>
                        <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
                          {flag.description}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>

            <section className="panel" style={{ marginBottom: '18px' }}>
              <div className="panel-header">
                <h2 className="panel-title">Webcam Snapshots</h2>
                <span className="badge badge-neutral">
                  {detail.webcam_snapshots?.length || 0} capture(s)
                </span>
              </div>
              <div className="panel-body">
                {!detail.webcam_snapshots || detail.webcam_snapshots.length === 0 ? (
                  <div className="empty-state" style={{ padding: '24px 12px' }}>
                    No webcam snapshots have been uploaded for this session.
                  </div>
                ) : (
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fill, minmax(210px, 1fr))',
                      gap: '14px',
                    }}
                  >
                    {detail.webcam_snapshots.map((snap) => (
                      <AuthenticatedSnapshotCard
                        key={snap.id}
                        snapshot={snap}
                        reviewerKey={reviewerKey}
                      />
                    ))}
                  </div>
                )}
              </div>
            </section>

            <div className="audit-grid">
              <section className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">Submitted Code</h2>
                  {detail.submission && (
                    <span className="badge badge-neutral mono">
                      {detail.submission.language}
                    </span>
                  )}
                </div>
                <div className="panel-body">
                  {detail.submission ? (
                    <CodeViewer
                      code={detail.submission.code}
                      language={detail.submission.language}
                      height="460px"
                    />
                  ) : (
                    <div className="empty-state">
                      No code submission has been recorded for this session yet.
                    </div>
                  )}
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">Integrity Event Timeline</h2>
                  <span style={{ fontSize: '12.5px', color: 'var(--text-muted)' }}>
                    {detail.events?.length || 0} event(s)
                  </span>
                </div>
                <div className="panel-body">
                  {!detail.events || detail.events.length === 0 ? (
                    <div className="empty-state">
                      No integrity events were received for this session.
                    </div>
                  ) : (
                    <div className="timeline">
                      {detail.events.map((ev) => (
                        <div key={ev.id || ev.event_uuid} className="timeline-item">
                          <div className="timeline-top">
                            <span className={`badge ${eventBadgeClass(ev.event_type)}`}>
                              {ev.event_type}
                            </span>
                            <span className="mono" style={{ fontSize: '11.5px', color: 'var(--text-muted)' }}>
                              {formatTimestamp(ev.event_timestamp)}
                            </span>
                          </div>
                          <div className="timeline-meta">
                            {renderMetadataEntries(ev.metadata)}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </section>
            </div>
          </>
        ) : null}
      </main>
    </>
  );
}
