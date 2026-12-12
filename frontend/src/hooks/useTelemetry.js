import { useCallback, useEffect, useRef, useState } from 'react';
import { uploadWebcamSnapshot } from '../services/api';
import { generateEventUuid, TelemetryQueue } from '../services/telemetryQueue';

const SNAPSHOT_INTERVAL_MS = 30000;
const INITIAL_CAPTURE_DELAY_MS = 1500;
const MAX_PENDING_SNAPSHOTS = 20;
const BASE_UPLOAD_RETRY_MS = 2000;
const MAX_UPLOAD_RETRY_MS = 30000;

export function useTelemetry({
  sessionId,
  sessionToken,
  active,
  consentAcknowledged = false,
}) {
  const queueRef = useRef(null);
  const isAwayRef = useRef(false);
  const editorCleanupRef = useRef(null);

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const snapshotQueueRef = useRef([]);
  const uploadingRef = useRef(false);
  const uploadedIdsRef = useRef(new Set());
  const retryTimerRef = useRef(null);
  const retryAttemptRef = useRef(0);
  const captureTimerRef = useRef(null);
  const initialCaptureTimerRef = useRef(null);
  const stoppedRef = useRef(false);

  const [queueStatus, setQueueStatus] = useState({
    pendingCount: 0,
    syncState: 'synced',
    lastSyncedAt: null,
  });
  const [snapshotCount, setSnapshotCount] = useState(0);
  const [cameraStatus, setCameraStatus] = useState('idle');
  const [cameraMessage, setCameraMessage] = useState('');
  const [snapshotUploadState, setSnapshotUploadState] = useState({
    pendingCount: 0,
    status: 'idle',
  });

  const stopWebcamResources = useCallback(() => {
    stoppedRef.current = true;
    if (initialCaptureTimerRef.current) {
      clearTimeout(initialCaptureTimerRef.current);
      initialCaptureTimerRef.current = null;
    }
    if (captureTimerRef.current) {
      clearInterval(captureTimerRef.current);
      captureTimerRef.current = null;
    }
    if (retryTimerRef.current) {
      clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        try {
          track.stop();
        } catch {
          // Ignore track stop errors during cleanup
        }
      }
      streamRef.current = null;
    }
    if (videoRef.current) {
      try {
        videoRef.current.srcObject = null;
      } catch {
        // Ignore DOM cleanup errors
      }
    }
    setCameraStatus('stopped');
  }, []);

  const flushSnapshotQueue = useCallback(async () => {
    if (uploadingRef.current || snapshotQueueRef.current.length === 0 || !sessionToken) {
      return;
    }

    uploadingRef.current = true;
    setSnapshotUploadState({
      pendingCount: snapshotQueueRef.current.length,
      status: 'uploading',
    });

    while (snapshotQueueRef.current.length > 0) {
      const nextItem = snapshotQueueRef.current[0];

      if (uploadedIdsRef.current.has(nextItem.snapshotUuid)) {
        snapshotQueueRef.current.shift();
        continue;
      }

      try {
        await uploadWebcamSnapshot(sessionToken, nextItem);
        uploadedIdsRef.current.add(nextItem.snapshotUuid);
        snapshotQueueRef.current.shift();
        retryAttemptRef.current = 0;
        setSnapshotCount((prev) => prev + 1);
      } catch (error) {
        const httpStatus = error?.response?.status;
        if (httpStatus === 409 || httpStatus === 401 || httpStatus === 403) {
          // Session finalized or unauthorized: halt further snapshot uploads
          snapshotQueueRef.current = [];
          setSnapshotUploadState({ pendingCount: 0, status: 'stopped' });
          uploadingRef.current = false;
          return;
        }
        if (httpStatus === 400 || httpStatus === 413 || httpStatus === 415) {
          // Drop non-retryable invalid payload
          snapshotQueueRef.current.shift();
          continue;
        }

        // Network or 5xx error: keep item in queue and schedule backoff retry
        setSnapshotUploadState({
          pendingCount: snapshotQueueRef.current.length,
          status: 'retrying',
        });

        if (!stoppedRef.current && !retryTimerRef.current) {
          const delay = Math.min(
            MAX_UPLOAD_RETRY_MS,
            BASE_UPLOAD_RETRY_MS * Math.pow(2, retryAttemptRef.current)
          );
          retryAttemptRef.current += 1;
          retryTimerRef.current = setTimeout(() => {
            retryTimerRef.current = null;
            flushSnapshotQueue();
          }, delay);
        }
        uploadingRef.current = false;
        return;
      }
    }

    setSnapshotUploadState({ pendingCount: 0, status: 'synced' });
    uploadingRef.current = false;
  }, [sessionToken]);

  const captureAndEnqueueSnapshot = useCallback(
    (trigger) => {
      if (stoppedRef.current || !queueRef.current) return;

      const video = videoRef.current;
      const stream = streamRef.current;
      const activeTracks = stream ? stream.getVideoTracks() : [];
      const liveTrack = activeTracks.find((t) => t.readyState === 'live');

      if (!video || !liveTrack || video.readyState < 2 || !video.videoWidth || !video.videoHeight) {
        queueRef.current.enqueue('camera_capture_failed', {
          reason: 'video_stream_not_ready',
          trigger,
          session_id: sessionId,
        });
        return;
      }

      const targetWidth = Math.min(video.videoWidth, 640);
      const targetHeight = Math.max(
        1,
        Math.round((video.videoHeight / video.videoWidth) * targetWidth)
      );

      const canvas = document.createElement('canvas');
      canvas.width = targetWidth;
      canvas.height = targetHeight;
      const ctx = canvas.getContext('2d');
      if (!ctx) {
        queueRef.current.enqueue('camera_capture_failed', {
          reason: 'canvas_context_unavailable',
          trigger,
          session_id: sessionId,
        });
        return;
      }

      try {
        ctx.drawImage(video, 0, 0, targetWidth, targetHeight);
      } catch {
        queueRef.current.enqueue('camera_capture_failed', {
          reason: 'canvas_draw_failed',
          trigger,
          session_id: sessionId,
        });
        return;
      }

      canvas.toBlob(
        (blob) => {
          if (stoppedRef.current) return;
          if (!blob || blob.size === 0) {
            queueRef.current?.enqueue('camera_capture_failed', {
              reason: 'jpeg_blob_empty',
              trigger,
              session_id: sessionId,
            });
            return;
          }

          if (snapshotQueueRef.current.length >= MAX_PENDING_SNAPSHOTS) {
            snapshotQueueRef.current.shift();
          }

          snapshotQueueRef.current.push({
            snapshotUuid: generateEventUuid(),
            blob,
            capturedAt: new Date().toISOString(),
          });
          setSnapshotUploadState({
            pendingCount: snapshotQueueRef.current.length,
            status: 'uploading',
          });
          flushSnapshotQueue();
        },
        'image/jpeg',
        0.82
      );
    },
    [flushSnapshotQueue, sessionId]
  );

  useEffect(() => {
    if (!sessionId || !sessionToken || !active) {
      stopWebcamResources();
      if (queueRef.current) {
        queueRef.current.stop();
      }
      return undefined;
    }

    stoppedRef.current = false;

    const queue = new TelemetryQueue({
      sessionId,
      sessionToken,
      onStatusChange: (status) => setQueueStatus(status),
    });
    queueRef.current = queue;
    queue.start();

    isAwayRef.current = document.hidden || !document.hasFocus();

    const handleBlurOrHide = (event) => {
      if (isAwayRef.current) return;
      isAwayRef.current = true;
      queue.enqueue('integrity_blur', {
        trigger: event.type,
        visibility_state: document.visibilityState,
        session_id: sessionId,
      });
    };

    const handleFocusOrShow = (event) => {
      if (!isAwayRef.current) return;
      if (document.visibilityState !== 'visible') return;
      if (event.type === 'visibilitychange' && !document.hasFocus()) {
        return;
      }
      isAwayRef.current = false;
      queue.enqueue('integrity_focus', {
        trigger: event.type,
        visibility_state: document.visibilityState,
        session_id: sessionId,
      });
    };

    const handleVisibilityChange = (event) => {
      if (document.hidden) {
        handleBlurOrHide(event);
      } else {
        handleFocusOrShow(event);
      }
    };

    const handleOnline = () => {
      retryAttemptRef.current = 0;
      flushSnapshotQueue();
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('blur', handleBlurOrHide);
    window.addEventListener('focus', handleFocusOrShow);
    window.addEventListener('online', handleOnline);

    // Gate real webcam access strictly on explicit candidate consent
    let effectCancelled = false;
    const trackEndedCleanups = [];

    const initializeWebcam = async () => {
      if (!consentAcknowledged) {
        setCameraStatus('consent_required');
        setCameraMessage('Webcam consent is required before accessing the camera.');
        return;
      }

      if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== 'function') {
        setCameraStatus('error');
        setCameraMessage('Browser camera API (getUserMedia) is unavailable.');
        queue.enqueue('camera_capture_failed', {
          reason: 'media_devices_unavailable',
          session_id: sessionId,
        });
        return;
      }

      setCameraStatus('requesting');
      setCameraMessage('Requesting webcam permission...');

      try {
        const mediaStream = await navigator.mediaDevices.getUserMedia({
          video: {
            width: { ideal: 640 },
            height: { ideal: 360 },
            facingMode: 'user',
          },
          audio: false,
        });

        if (effectCancelled || stoppedRef.current) {
          for (const track of mediaStream.getTracks()) {
            track.stop();
          }
          return;
        }

        streamRef.current = mediaStream;
        setCameraStatus('active');
        setCameraMessage('Live webcam active. Snapshots captured every 30s.');

        if (videoRef.current) {
          videoRef.current.srcObject = mediaStream;
          videoRef.current.play().catch(() => {});
        }

        for (const track of mediaStream.getVideoTracks()) {
          const onEnded = () => {
            if (effectCancelled || stoppedRef.current) return;
            setCameraStatus('disconnected');
            setCameraMessage('Webcam stream disconnected during assessment.');
            queue.enqueue('camera_disconnected', {
              track_label: track.label || 'unknown',
              session_id: sessionId,
            });
          };
          track.addEventListener('ended', onEnded);
          trackEndedCleanups.push(() => track.removeEventListener('ended', onEnded));
        }

        initialCaptureTimerRef.current = setTimeout(() => {
          captureAndEnqueueSnapshot('initial');
        }, INITIAL_CAPTURE_DELAY_MS);

        captureTimerRef.current = setInterval(() => {
          captureAndEnqueueSnapshot('interval_30s');
        }, SNAPSHOT_INTERVAL_MS);
      } catch (err) {
        if (effectCancelled || stoppedRef.current) return;
        const errName = err?.name || 'Error';
        const isPermissionDenied =
          errName === 'NotAllowedError' || errName === 'PermissionDeniedError';

        if (isPermissionDenied) {
          setCameraStatus('denied');
          setCameraMessage('Camera permission denied. Incident logged for review.');
          queue.enqueue('camera_permission_denied', {
            error_name: errName,
            session_id: sessionId,
          });
        } else {
          setCameraStatus('error');
          setCameraMessage(`Webcam unavailable (${errName}). Incident logged for review.`);
          queue.enqueue('camera_capture_failed', {
            reason: errName,
            session_id: sessionId,
          });
        }
      }
    };

    initializeWebcam();

    return () => {
      effectCancelled = true;
      for (const cleanupTrackListener of trackEndedCleanups) {
        cleanupTrackListener();
      }
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      window.removeEventListener('blur', handleBlurOrHide);
      window.removeEventListener('focus', handleFocusOrShow);
      window.removeEventListener('online', handleOnline);
      stopWebcamResources();
      queue.stop();
    };
  }, [
    sessionId,
    sessionToken,
    active,
    consentAcknowledged,
    captureAndEnqueueSnapshot,
    flushSnapshotQueue,
    stopWebcamResources,
  ]);

  const attachEditorListeners = useCallback(
    (editor) => {
      if (editorCleanupRef.current) {
        editorCleanupRef.current();
        editorCleanupRef.current = null;
      }
      if (!editor) return;

      const domNode = editor.getDomNode();
      let domFallbackTimer = null;

      const recordPaste = (charCount, clipboardAccessible, source) => {
        if (!queueRef.current) return;
        // Security requirement: NEVER include actual clipboard text in metadata
        queueRef.current.enqueue('clipboard_paste', {
          char_count: Math.max(0, Number(charCount) || 0),
          clipboard_accessible: clipboardAccessible,
          source,
          session_id: sessionId,
        });
      };

      const onDidPasteDisposable = editor.onDidPaste((event) => {
        if (domFallbackTimer) {
          clearTimeout(domFallbackTimer);
          domFallbackTimer = null;
        }

        let charCount = 0;
        try {
          const model = editor.getModel();
          if (model && event?.range) {
            charCount = model.getValueInRange(event.range).length;
          }
        } catch {
          charCount = 0;
        }

        recordPaste(charCount, true, 'monaco_onDidPaste');
      });

      const handleDomPaste = (event) => {
        let charCount = 0;
        let clipboardAccessible = true;

        try {
          const text = event.clipboardData?.getData('text/plain');
          if (typeof text === 'string') {
            charCount = text.length;
          } else {
            clipboardAccessible = false;
          }
        } catch {
          clipboardAccessible = false;
          charCount = 0;
        }

        if (domFallbackTimer) {
          clearTimeout(domFallbackTimer);
        }
        domFallbackTimer = setTimeout(() => {
          domFallbackTimer = null;
          recordPaste(charCount, clipboardAccessible, 'dom_paste_fallback');
        }, 60);
      };

      if (domNode) {
        domNode.addEventListener('paste', handleDomPaste, true);
      }

      const cleanup = () => {
        if (domFallbackTimer) {
          clearTimeout(domFallbackTimer);
          domFallbackTimer = null;
        }
        onDidPasteDisposable.dispose();
        if (domNode) {
          domNode.removeEventListener('paste', handleDomPaste, true);
        }
      };

      const onDisposeDisposable = editor.onDidDispose(cleanup);

      editorCleanupRef.current = () => {
        cleanup();
        onDisposeDisposable.dispose();
      };
    },
    [sessionId]
  );

  const flushBeforeSubmit = useCallback(async () => {
    await Promise.allSettled([
      queueRef.current ? queueRef.current.flush() : Promise.resolve(),
      flushSnapshotQueue(),
    ]);
  }, [flushSnapshotQueue]);

  const stopTelemetry = useCallback(() => {
    stopWebcamResources();
    if (queueRef.current) {
      queueRef.current.stop();
    }
    if (editorCleanupRef.current) {
      editorCleanupRef.current();
      editorCleanupRef.current = null;
    }
  }, [stopWebcamResources]);

  return {
    queueStatus,
    videoRef,
    cameraStatus,
    cameraMessage,
    snapshotUploadState,
    snapshotCount,
    attachEditorListeners,
    flushBeforeSubmit,
    stopTelemetry,
  };
}
