import { useEffect, useRef, useState } from 'react';

export function formatMMSS(totalSeconds) {
  const safeSeconds = Math.max(0, Math.floor(totalSeconds));
  const minutes = Math.floor(safeSeconds / 60);
  const seconds = safeSeconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

/**
 * Authoritative countdown hook anchored to server_time and monotonic performance.now()
 * so modifying the local OS clock cannot extend the assessment timer.
 */
export function useCountdown({ expiresAtIso, serverTimeIso, enabled, onExpire }) {
  const [remainingSeconds, setRemainingSeconds] = useState(null);
  const expiredCalledRef = useRef(false);
  const onExpireRef = useRef(onExpire);

  useEffect(() => {
    onExpireRef.current = onExpire;
  }, [onExpire]);

  useEffect(() => {
    if (!expiresAtIso) {
      setRemainingSeconds(null);
      return undefined;
    }

    const expiresAtMs = Date.parse(expiresAtIso);
    const serverAnchorMs = serverTimeIso ? Date.parse(serverTimeIso) : Date.now();
    const perfAnchorMs = performance.now();
    expiredCalledRef.current = false;

    const computeRemaining = () => {
      const elapsedSinceSync = performance.now() - perfAnchorMs;
      const authoritativeNowMs = serverAnchorMs + elapsedSinceSync;
      const diffMs = expiresAtMs - authoritativeNowMs;
      return diffMs <= 0 ? 0 : Math.ceil(diffMs / 1000);
    };

    const initialRemaining = computeRemaining();
    setRemainingSeconds(initialRemaining);

    if (!enabled) {
      return undefined;
    }

    if (initialRemaining === 0) {
      expiredCalledRef.current = true;
      onExpireRef.current?.();
      return undefined;
    }

    const intervalId = setInterval(() => {
      const next = computeRemaining();
      setRemainingSeconds(next);

      if (next === 0 && !expiredCalledRef.current) {
        expiredCalledRef.current = true;
        clearInterval(intervalId);
        onExpireRef.current?.();
      }
    }, 250);

    return () => clearInterval(intervalId);
  }, [expiresAtIso, serverTimeIso, enabled]);

  return {
    remainingSeconds,
    formattedTime: remainingSeconds === null ? '--:--' : formatMMSS(remainingSeconds),
    isUrgent: remainingSeconds !== null && remainingSeconds <= 120 && remainingSeconds > 0,
  };
}
