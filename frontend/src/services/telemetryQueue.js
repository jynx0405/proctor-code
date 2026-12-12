import { sendTelemetryEvents } from './api';

const QUEUE_PREFIX = 'proctorcode_telemetry_queue_';
const SENT_IDS_PREFIX = 'proctorcode_telemetry_sent_';
const MAX_SENT_CACHE = 300;
const BASE_RETRY_MS = 2000;
const MAX_RETRY_MS = 30000;

export function generateEventUuid() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `evt-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export class TelemetryQueue {
  constructor({ sessionId, sessionToken, onStatusChange }) {
    this.sessionId = sessionId;
    this.sessionToken = sessionToken;
    this.onStatusChange = onStatusChange || (() => {});
    this.queueKey = `${QUEUE_PREFIX}${sessionId}`;
    this.sentKey = `${SENT_IDS_PREFIX}${sessionId}`;

    this.queue = this._loadQueue();
    this.sentIds = this._loadSentIds();
    this.flushing = false;
    this.stopped = false;
    this.retryAttempt = 0;
    this.retryTimer = null;
    this.periodicTimer = null;
    this.syncState = this.queue.length > 0 ? 'offline' : 'synced';
    this.lastSyncedAt = null;

    this._handleOnline = () => {
      this.retryAttempt = 0;
      this.flush();
    };
  }

  start() {
    this.stopped = false;
    window.addEventListener('online', this._handleOnline);
    this.periodicTimer = setInterval(() => {
      if (this.queue.length > 0) {
        this.flush();
      }
    }, 3000);

    if (this.queue.length > 0) {
      this.flush();
    } else {
      this._emitStatus();
    }
  }

  stop() {
    this.stopped = true;
    window.removeEventListener('online', this._handleOnline);
    if (this.periodicTimer) {
      clearInterval(this.periodicTimer);
      this.periodicTimer = null;
    }
    if (this.retryTimer) {
      clearTimeout(this.retryTimer);
      this.retryTimer = null;
    }
  }

  enqueue(eventType, metadata = {}, timestampIso = null) {
    if (this.stopped) return null;

    const eventUuid = generateEventUuid();
    if (this.sentIds.has(eventUuid)) {
      return null;
    }

    const event = {
      event_uuid: eventUuid,
      event_type: eventType,
      event_timestamp: timestampIso || new Date().toISOString(),
      metadata,
    };

    this.queue.push(event);
    this._persistQueue();
    this._emitStatus();

    if (!this.flushing && !this.retryTimer) {
      this.flush();
    }
    return event;
  }

  async flush() {
    if (this.flushing || this.queue.length === 0) {
      return;
    }

    this.flushing = true;
    this.syncState = 'syncing';
    this._emitStatus();

    const batch = this.queue.slice(0, 50);

    try {
      await sendTelemetryEvents(this.sessionToken, batch);

      const flushedIds = new Set(batch.map((ev) => ev.event_uuid));
      this.queue = this.queue.filter((ev) => !flushedIds.has(ev.event_uuid));
      for (const id of flushedIds) {
        this.sentIds.add(id);
      }
      this._trimSentIds();
      this._persistQueue();
      this._persistSentIds();

      this.retryAttempt = 0;
      this.lastSyncedAt = new Date().toISOString();
      this.syncState = this.queue.length > 0 ? 'syncing' : 'synced';
      this._emitStatus();

      if (this.queue.length > 0 && !this.stopped) {
        this.flushing = false;
        return this.flush();
      }
    } catch (error) {
      const httpStatus = error?.response?.status;
      if (httpStatus === 409 || httpStatus === 401) {
        // Session finalized or unauthorized: clear unsendable queue and halt retries
        this.queue = [];
        this._persistQueue();
        this.syncState = 'synced';
        this.stop();
        this._emitStatus();
      } else if (httpStatus === 422) {
        // Drop malformed batch head so queue does not permanently wedge
        const droppedIds = new Set(batch.map((ev) => ev.event_uuid));
        this.queue = this.queue.filter((ev) => !droppedIds.has(ev.event_uuid));
        this._persistQueue();
        this.syncState = 'error';
        this._emitStatus();
      } else {
        // Network error or 5xx: retain events in localStorage and schedule exponential backoff
        this.syncState = 'offline';
        this._emitStatus();
        this._scheduleRetry();
      }
    } finally {
      this.flushing = false;
    }
  }

  _scheduleRetry() {
    if (this.stopped || this.retryTimer) return;
    const delay = Math.min(
      MAX_RETRY_MS,
      BASE_RETRY_MS * Math.pow(2, this.retryAttempt)
    );
    this.retryAttempt += 1;
    this.retryTimer = setTimeout(() => {
      this.retryTimer = null;
      if (!this.stopped) {
        this.flush();
      }
    }, delay);
  }

  _emitStatus() {
    this.onStatusChange({
      pendingCount: this.queue.length,
      syncState: this.syncState,
      lastSyncedAt: this.lastSyncedAt,
    });
  }

  _loadQueue() {
    try {
      const raw = localStorage.getItem(this.queueKey);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  _persistQueue() {
    try {
      localStorage.setItem(this.queueKey, JSON.stringify(this.queue));
    } catch {
      // Ignore storage quota issues safely
    }
  }

  _loadSentIds() {
    try {
      const raw = localStorage.getItem(this.sentKey);
      const parsed = raw ? JSON.parse(raw) : [];
      return new Set(Array.isArray(parsed) ? parsed : []);
    } catch {
      return new Set();
    }
  }

  _trimSentIds() {
    if (this.sentIds.size > MAX_SENT_CACHE) {
      const arr = Array.from(this.sentIds);
      this.sentIds = new Set(arr.slice(arr.length - MAX_SENT_CACHE));
    }
  }

  _persistSentIds() {
    try {
      localStorage.setItem(this.sentKey, JSON.stringify(Array.from(this.sentIds)));
    } catch {
      // Ignore storage quota issues safely
    }
  }
}
