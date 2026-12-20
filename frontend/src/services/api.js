// Live Khidki Backend API Client (proxied via Vite /api -> http://127.0.0.1:8000)
export const API_CONFIG = {
  MODE: 'LIVE_LOCAL_PROXY',
  BASE_URL: '/api/v1',
  BACKEND_CONSOLE_URL: 'http://127.0.0.1:8000/',
};

function defaultHeaders(extra = {}) {
  return {
    'Content-Type': 'application/json',
    'X-Khidki-Role': 'ward_admin',
    'X-Khidki-User': 'frontend-ui',
    ...extra,
  };
}

export async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_CONFIG.BASE_URL}${path}`, {
    ...options,
    headers: defaultHeaders(options.headers),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data?.error?.message || data?.message || `HTTP ${res.status}`);
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

export const khidkiApi = {
  health: () => apiFetch('/health'),
  listHouseholds: (wardId) =>
    apiFetch(`/households${wardId ? `?ward_id=${encodeURIComponent(wardId)}` : ''}`),
  getRules: () => apiFetch('/rules'),
  listEscalations: () => apiFetch('/escalations'),
  getChatHistory: (householdId) =>
    apiFetch(`/nami/history?household_id=${encodeURIComponent(householdId)}`),
  namiConverse: ({ household_id, utterance, checkin_id = null, reset_session = false }) =>
    apiFetch('/nami/converse', {
      method: 'POST',
      body: JSON.stringify({ household_id, utterance, checkin_id, reset_session }),
    }),
  namiSpeak: ({ text, voice = 'auto' }) =>
    apiFetch('/nami/speak', {
      method: 'POST',
      body: JSON.stringify({ text, voice }),
    }),
  namiTranscribeAudio: ({ audio_base64, mime = 'audio/webm', language = 'auto' }) =>
    apiFetch('/nami/transcribe-audio', {
      method: 'POST',
      body: JSON.stringify({ audio_base64, mime, language }),
    }),
  namiEndSession: (household_id, reason = 'user_ended') =>
    apiFetch('/nami/end', {
      method: 'POST',
      body: JSON.stringify({ household_id, reason }),
    }),
};
