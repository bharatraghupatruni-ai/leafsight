/**
 * Shared credentialed API client for LEAFSIGHT authentication & account endpoints.
 * Never reads or writes tokens in localStorage — relies strictly on HttpOnly cookies
 * plus the readable double-submit CSRF cookie (`ls_csrf`).
 */
import { API_BASE_URL } from '../config';

const CSRF_COOKIE_NAME = 'ls_csrf';
const STATE_CHANGING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

let inflightRefreshPromise = null;

export function getCookie(name) {
  if (typeof document === 'undefined') return '';
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : '';
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

export function extractApiErrorMessage(data, fallback = 'Request failed. Please try again.') {
  if (!data) return fallback;
  if (typeof data === 'string') return data;
  if (typeof data.detail === 'string') return data.detail;
  if (Array.isArray(data.detail) && data.detail.length > 0) {
    const first = data.detail[0];
    if (first && typeof first.msg === 'string') {
      return first.msg.replace(/^Value error,\s*/i, '');
    }
  }
  if (typeof data.message === 'string') return data.message;
  return fallback;
}

async function parseJsonSafe(res) {
  try {
    return await res.json();
  } catch {
    return null;
  }
}

async function ensureCsrfToken() {
  const existing = getCookie(CSRF_COOKIE_NAME);
  if (existing) return existing;
  try {
    const res = await fetch(`${API_BASE_URL}/api/auth/csrf`, {
      method: 'GET',
      credentials: 'include',
    });
    if (!res.ok) return '';
    const data = await parseJsonSafe(res);
    return (data && data.csrf_token) || getCookie(CSRF_COOKIE_NAME);
  } catch {
    return '';
  }
}

async function performSingleFlightRefresh() {
  if (!inflightRefreshPromise) {
    inflightRefreshPromise = (async () => {
      const csrf = await ensureCsrfToken();
      const headers = {};
      if (csrf) headers['X-CSRF-Token'] = csrf;
      const res = await fetch(`${API_BASE_URL}/api/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers,
      });
      if (!res.ok) {
        return null;
      }
      return await parseJsonSafe(res);
    })().finally(() => {
      inflightRefreshPromise = null;
    });
  }
  return inflightRefreshPromise;
}

export async function apiFetch(
  path,
  {
    method = 'GET',
    body,
    headers: extraHeaders = {},
    retryOnUnauthorized = true,
    signal,
  } = {}
) {
  const upperMethod = method.toUpperCase();
  const headers = { ...extraHeaders };

  if (body !== undefined && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }

  if (STATE_CHANGING_METHODS.has(upperMethod)) {
    const csrf = getCookie(CSRF_COOKIE_NAME) || (await ensureCsrfToken());
    if (csrf) {
      headers['X-CSRF-Token'] = csrf;
    }
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: upperMethod,
    credentials: 'include',
    cache: 'no-store',
    headers,
    body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    signal,
  });

  if (
    res.status === 401 &&
    retryOnUnauthorized &&
    !path.startsWith('/api/auth/login') &&
    !path.startsWith('/api/auth/refresh') &&
    !path.startsWith('/api/auth/register')
  ) {
    const refreshed = await performSingleFlightRefresh();
    if (refreshed && refreshed.user) {
      return apiFetch(path, {
        method: upperMethod,
        body,
        headers: extraHeaders,
        retryOnUnauthorized: false,
        signal,
      });
    }
  }

  const data = await parseJsonSafe(res);
  if (!res.ok) {
    throw new ApiError(extractApiErrorMessage(data, `Request failed (${res.status}).`), res.status, data);
  }
  return data;
}
