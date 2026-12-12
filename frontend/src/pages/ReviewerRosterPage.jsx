import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Navbar from '../components/Navbar';
import StatusBadge from '../components/StatusBadge';
import { fetchReviewerSessions } from '../services/api';
import {
  clearReviewerKey,
  loadReviewerKey,
  saveReviewerKey,
} from '../services/sessionStorageService';

const STATUS_FILTERS = ['', 'In-Progress', 'Submitted', 'Expired'];

function formatDateTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

export default function ReviewerRosterPage() {
  const [reviewerKey, setReviewerKey] = useState(() => loadReviewerKey());
  const [keyInput, setKeyInput] = useState('');
  const [authError, setAuthError] = useState('');

  const [sessions, setSessions] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadSessions = useCallback(
    async (activeKey, filterVal) => {
      if (!activeKey) return;
      setLoading(true);
      setError('');
      setAuthError('');
      try {
        const data = await fetchReviewerSessions(activeKey, filterVal);
        setSessions(Array.isArray(data) ? data : []);
      } catch (err) {
        const code = err?.response?.status;
        if (code === 401 || code === 403) {
          clearReviewerKey();
          setReviewerKey('');
          setAuthError('Invalid or missing reviewer API key.');
        } else {
          setError('Failed to fetch assessment sessions from backend.');
        }
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    if (reviewerKey) {
      loadSessions(reviewerKey, statusFilter);
    }
  }, [reviewerKey, statusFilter, loadSessions]);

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

  const handleSignOut = () => {
    clearReviewerKey();
    setReviewerKey('');
    setSessions([]);
  };

  return (
    <>
      <Navbar />
      <main className="page-container">
        <div className="toolbar-row">
          <div>
            <h1 style={{ margin: 0, fontSize: '22px' }}>Reviewer Roster</h1>
            <p style={{ margin: '4px 0 0', fontSize: '14px', color: 'var(--text-secondary)' }}>
              Inspect candidate assessment statuses, submission timestamps, and integrity flags.
            </p>
          </div>
          {reviewerKey && (
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => loadSessions(reviewerKey, statusFilter)}
                disabled={loading}
              >
                {loading ? 'Refreshing...' : 'Refresh'}
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleSignOut}
              >
                Lock Reviewer Access
              </button>
            </div>
          )}
        </div>

        {!reviewerKey ? (
          <div className="panel" style={{ maxWidth: '460px', margin: '40px auto', padding: '24px' }}>
            <h2 style={{ margin: '0 0 8px', fontSize: '18px' }}>Reviewer Authentication</h2>
            <p style={{ margin: '0 0 16px', fontSize: '13.5px', color: 'var(--text-secondary)' }}>
              Enter the configured <code>REVIEWER_API_KEY</code> to inspect candidate submissions and audit logs.
            </p>
            {authError && <div className="alert alert-error">{authError}</div>}
            <form onSubmit={handleKeySubmit}>
              <div className="form-group">
                <label className="form-label" htmlFor="reviewer-key-input">
                  Reviewer API Key
                </label>
                <input
                  id="reviewer-key-input"
                  type="password"
                  className="form-input"
                  placeholder="Enter reviewer API key"
                  value={keyInput}
                  onChange={(e) => setKeyInput(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
                Access Reviewer Dashboard
              </button>
            </form>
          </div>
        ) : (
          <div className="panel">
            <div className="panel-header" style={{ flexWrap: 'wrap' }}>
              <div className="filter-tabs" role="tablist" aria-label="Filter by session status">
                {STATUS_FILTERS.map((status) => (
                  <button
                    key={status || 'all'}
                    type="button"
                    className={`filter-tab ${statusFilter === status ? 'active' : ''}`}
                    onClick={() => setStatusFilter(status)}
                  >
                    {status || 'All Sessions'}
                  </button>
                ))}
              </div>
              <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>
                {sessions.length} session{sessions.length === 1 ? '' : 's'}
              </span>
            </div>

            {error && (
              <div className="alert alert-error" style={{ margin: '16px' }}>
                {error}
              </div>
            )}

            {loading ? (
              <div className="empty-state">Loading candidate sessions...</div>
            ) : sessions.length === 0 ? (
              <div className="empty-state">
                <p style={{ margin: 0, fontWeight: 500 }}>No assessment sessions found.</p>
                <p style={{ margin: '6px 0 0', fontSize: '13px' }}>
                  {statusFilter
                    ? `No sessions match the "${statusFilter}" filter.`
                    : 'Candidate sessions will appear here once an assessment begins.'}
                </p>
              </div>
            ) : (
              <div className="table-wrapper">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Candidate</th>
                      <th>Question</th>
                      <th>Session ID</th>
                      <th>Status</th>
                      <th>Started</th>
                      <th>Submitted</th>
                      <th>Flags</th>
                      <th>Score</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sessions.map((item) => (
                      <tr key={item.session_id}>
                        <td>
                          <div style={{ fontWeight: 600 }}>{item.candidate_name}</div>
                          <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                            {item.candidate_email}
                          </div>
                        </td>
                        <td style={{ fontSize: '13px', fontWeight: 500 }}>
                          {item.question_title || 'Two Sum'}
                        </td>
                        <td className="mono" style={{ fontSize: '12px' }} title={item.session_id}>
                          {item.session_id.slice(0, 8)}...
                        </td>
                        <td>
                          <StatusBadge status={item.status} />
                        </td>
                        <td style={{ fontSize: '12.5px' }}>{formatDateTime(item.started_at)}</td>
                        <td style={{ fontSize: '12.5px' }}>{formatDateTime(item.submitted_at)}</td>
                        <td>
                          {item.flagged_event_count > 0 ? (
                            <span className="badge badge-warning">
                              {item.flagged_event_count} flag{item.flagged_event_count === 1 ? '' : 's'}
                            </span>
                          ) : (
                            <span className="badge badge-neutral">0 flags</span>
                          )}
                        </td>
                        <td>{item.score !== null && item.score !== undefined ? item.score : '—'}</td>
                        <td>
                          <Link
                            to={`/reviewer/sessions/${item.session_id}`}
                            className="btn btn-secondary btn-sm"
                          >
                            View Details
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </main>
    </>
  );
}
