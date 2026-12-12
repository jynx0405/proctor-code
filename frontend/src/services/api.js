import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export async function startSession(payload) {
  const response = await apiClient.post('/api/sessions/start', payload);
  return response.data;
}

export async function fetchCurrentSession(sessionToken) {
  const response = await apiClient.get('/api/sessions/current', {
    headers: {
      Authorization: `Bearer ${sessionToken}`,
    },
  });
  return response.data;
}

export async function sendTelemetryEvents(sessionToken, events) {
  const response = await apiClient.post(
    '/api/sessions/events',
    { events },
    {
      headers: {
        Authorization: `Bearer ${sessionToken}`,
      },
    }
  );
  return response.data;
}

export async function uploadWebcamSnapshot(
  sessionToken,
  { blob, snapshotUuid, capturedAt }
) {
  const formData = new FormData();
  formData.append('image', blob, `${snapshotUuid}.jpg`);
  formData.append('snapshot_uuid', snapshotUuid);
  if (capturedAt) {
    formData.append('captured_at', capturedAt);
  }

  const response = await apiClient.post('/api/sessions/snapshot', formData, {
    headers: {
      Authorization: `Bearer ${sessionToken}`,
      'Content-Type': undefined,
    },
  });
  return response.data;
}

export async function submitAssessment(sessionToken, payload) {
  const response = await apiClient.post('/api/sessions/submit', payload, {
    headers: {
      Authorization: `Bearer ${sessionToken}`,
    },
  });
  return response.data;
}

export async function fetchReviewerSessions(reviewerKey, statusFilter = '') {
  const params = statusFilter ? { status: statusFilter } : {};
  const response = await apiClient.get('/api/reviewer/sessions', {
    params,
    headers: {
      'X-Reviewer-Key': reviewerKey,
    },
  });
  return response.data;
}

export async function fetchReviewerSessionDetail(reviewerKey, sessionId) {
  const response = await apiClient.get(`/api/reviewer/sessions/${sessionId}`, {
    headers: {
      'X-Reviewer-Key': reviewerKey,
    },
  });
  return response.data;
}

export async function fetchReviewerSnapshotBlob(reviewerKey, imageUrl) {
  const response = await apiClient.get(imageUrl, {
    responseType: 'blob',
    headers: {
      'X-Reviewer-Key': reviewerKey,
    },
  });
  return response.data;
}

export async function updateReviewerSessionScore(reviewerKey, sessionId, score) {
  const response = await apiClient.patch(
    `/api/reviewer/sessions/${sessionId}/score`,
    { score },
    {
      headers: {
        'X-Reviewer-Key': reviewerKey,
      },
    }
  );
  return response.data;
}
