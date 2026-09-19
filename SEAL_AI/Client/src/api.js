const API_BASE_URL = (import.meta.env.VITE_SEAL_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '');
const getStoredToken = () => localStorage.getItem('seal.token') || import.meta.env.VITE_SEAL_AUTH_TOKEN || '';

function headers(extra = {}) {
  const result = { ...extra };
  const token = getStoredToken();
  if (token) result.Authorization = `Bearer ${token}`;
  return result;
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: headers(options.headers || {}),
  });

  const text = await response.text();
  let body = {};
  try { body = text ? JSON.parse(text) : {}; } catch { body = { raw: text }; }

  if (!response.ok) {
    const message =
      body?.detail ||
      body?.error?.message ||
      body?.error ||
      body?.raw ||
      `Request failed (${response.status})`;
    throw new Error(String(message));
  }
  return body;
}

export const api = {
  baseUrl: API_BASE_URL,

  login: async (email, password) => {
    const data = await request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });

    if (data?.token) {
      localStorage.setItem('seal.token', data.token);
      if (data.user) localStorage.setItem('seal.user', JSON.stringify(data.user));
    }

    return data;
  },

  logout: () => {
    localStorage.removeItem('seal.token');
    localStorage.removeItem('seal.user');
    window.dispatchEvent(new Event('seal-auth-changed'));
  },

  me: () => {
    const storedUser = localStorage.getItem('seal.user');
    if (storedUser) return JSON.parse(storedUser);
    return null;
  },

  me: () => request('/auth/me'),

  health: () => request('/health'),
  status: () => request('/status'),

  listChats: async () => {
    const data = await request('/chats');
    return Array.isArray(data) ? data : (data.chats || data.items || []);
  },

  getChat: (id) => request(`/chats/${encodeURIComponent(id)}`),

  createChat: (title = 'New chat') => request('/chats', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  }),

  deleteChat: (id) => request(`/chats/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  }),

  upload: async (file) => {
    const form = new FormData();
    form.append('file', file);
    return request('/upload', { method: 'POST', body: form });
  },

  startRun: (task, chatId, files = []) => request('/run', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(globalThis.crypto?.randomUUID
        ? { 'Idempotency-Key': globalThis.crypto.randomUUID() }
        : {}),
    },
    body: JSON.stringify({ task, chat_id: chatId, files }),
  }),

  getRun: (sid) => request(`/run/${encodeURIComponent(sid)}`),

  cancelRun: () => request('/cancel', { method: 'POST' }),

  subscribeEvents(onEvent, onError) {
    const source = new EventSource(`${API_BASE_URL}/stream`);
    source.onmessage = (event) => {
      try {
        onEvent?.(JSON.parse(event.data));
      } catch {
        // Ignore malformed SSE frames.
      }
    };
    source.onerror = (event) => onError?.(event);
    return () => source.close();
  },

  listKnowledgeDocuments: async () => {
    const data = await request('/kb/docs');
    return data.docs || [];
  },

  addKnowledgeDocuments: async (files) => {
    const form = new FormData();
    files.forEach((file) => form.append('files', file));
    return request('/kb/add', { method: 'POST', body: form });
  },

  searchKnowledgeDocuments: async (query, k = 8) => {
    if (!query?.trim()) return { hits: [] };
    return request(`/kb/search?q=${encodeURIComponent(query.trim())}&k=${k}`);
  },

  listFiles: (path = '') =>
    request(`/files/list?path=${encodeURIComponent(path)}`),

  readFile: (path) => request('/files/read', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path }),
  }),
};

export async function waitForBackend(timeoutMs = 30000) {
  const start = Date.now();
  let lastError;

  while (Date.now() - start < timeoutMs) {
    try {
      const result = await api.health();
      if (result?.ok) return result;
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 400));
  }

  throw lastError || new Error('SEAL backend is not ready.');
}
