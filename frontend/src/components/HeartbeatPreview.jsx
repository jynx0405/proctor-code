export default function HeartbeatPreview({
  videoRef,
  cameraStatus,
  cameraMessage,
  snapshotCount,
  snapshotUploadState,
}) {
  const isErrorState =
    cameraStatus === 'denied' ||
    cameraStatus === 'disconnected' ||
    cameraStatus === 'error';

  const statusLabel = (() => {
    switch (cameraStatus) {
      case 'active':
        return 'Webcam Active';
      case 'requesting':
        return 'Requesting Camera';
      case 'denied':
        return 'Permission Denied';
      case 'disconnected':
        return 'Camera Disconnected';
      case 'error':
        return 'Camera Unavailable';
      case 'stopped':
        return 'Camera Stopped';
      default:
        return 'Initializing';
    }
  })();

  return (
    <div className="panel heartbeat-card">
      <div
        className="heartbeat-canvas"
        style={{
          width: 140,
          height: 82,
          position: 'relative',
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted
          style={{
            width: '100%',
            height: '100%',
            objectFit: 'cover',
            transform: 'scaleX(-1)',
            display: cameraStatus === 'active' ? 'block' : 'none',
          }}
        />
        {cameraStatus !== 'active' && (
          <span
            style={{
              color: isErrorState ? '#fca5a5' : '#94a3b8',
              fontSize: '11px',
              textAlign: 'center',
              padding: '6px',
            }}
          >
            {statusLabel}
          </span>
        )}
      </div>

      <div className="heartbeat-meta" style={{ flex: 1 }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '8px',
            marginBottom: '4px',
          }}
        >
          <strong>Live Webcam Proctoring</strong>
          <span
            className={`badge ${
              cameraStatus === 'active'
                ? 'badge-submitted'
                : isErrorState
                ? 'badge-high'
                : 'badge-neutral'
            }`}
          >
            {statusLabel}
          </span>
        </div>
        <div>
          {cameraMessage ||
            'A JPEG frame is captured every 30 seconds for reviewer audit.'}
        </div>
        <div style={{ marginTop: '4px' }} className="mono">
          Snapshots uploaded: {snapshotCount}
          {snapshotUploadState?.pendingCount > 0 &&
            ` (${snapshotUploadState.pendingCount} ${
              snapshotUploadState.status === 'retrying' ? 'retrying' : 'uploading'
            })`}
        </div>
      </div>
    </div>
  );
}
