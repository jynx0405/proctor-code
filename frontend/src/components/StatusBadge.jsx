export default function StatusBadge({ status }) {
  const normalized = (status || 'In-Progress').toLowerCase();

  let badgeClass = 'badge-neutral';
  if (normalized === 'in-progress') {
    badgeClass = 'badge-in-progress';
  } else if (normalized === 'submitted') {
    badgeClass = 'badge-submitted';
  } else if (normalized === 'expired') {
    badgeClass = 'badge-expired';
  }

  return <span className={`badge ${badgeClass}`}>{status || 'Unknown'}</span>;
}
