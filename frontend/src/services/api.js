import axios from 'axios';

/**
 * Centralized Axios configuration for ClauseWise.
 *
 * Backend base URL is configured via VITE_API_BASE_URL (default: http://localhost:8000/api).
 * Matches docs/API_CONTRACT.md endpoints:
 *   POST   /auth/register
 *   POST   /auth/login
 *   GET    /documents
 *   POST   /documents/upload
 *   GET    /documents/{id}
 *   DELETE /documents/{id}
 *   GET    /analysis/{id}
 *   POST   /analysis/{id}/run
 *   POST   /chat/{id}
 *   POST   /compare
 *   GET    /reports/{id}
 */
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://localhost:8000/api';

/**
 * Clear abstraction flag for temporary mock services while backend APIs are pending.
 * Set VITE_USE_MOCK_API=false in .env to send all requests directly to the live backend.
 */
export const USE_MOCK_API =
  String(import.meta.env.VITE_USE_MOCK_API ?? 'true').toLowerCase() === 'true';

/**
 * Security: Access tokens are held ONLY in memory (never localStorage/sessionStorage).
 * When the backend issues HttpOnly, Secure cookies, `withCredentials: true` ensures
 * the browser sends them automatically on every request.
 */
let inMemoryToken = null;
let unauthorizedHandler = null;

export function setAccessToken(token) {
  inMemoryToken = token || null;
}

export function getAccessToken() {
  return inMemoryToken;
}

export function clearAccessToken() {
  inMemoryToken = null;
}

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = typeof handler === 'function' ? handler : null;
}

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  timeout: 30000,
  headers: {
    Accept: 'application/json',
  },
});

api.interceptors.request.use(
  (config) => {
    if (inMemoryToken && !config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${inMemoryToken}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const isAuthRoute =
      error.config?.url?.includes('/auth/login') ||
      error.config?.url?.includes('/auth/register');

    if (status === 401 && !isAuthRoute && unauthorizedHandler) {
      clearAccessToken();
      unauthorizedHandler();
    }

    return Promise.reject(normalizeApiError(error));
  }
);

/**
 * Converts Axios or backend errors into a consistent user-friendly structure.
 */
export function normalizeApiError(error) {
  if (error?.isNormalized) return error;

  const status = error?.response?.status ?? null;
  const data = error?.response?.data;
  let message =
    data?.detail ||
    data?.message ||
    data?.error ||
    error?.message ||
    'An unexpected error occurred. Please try again.';

  if (Array.isArray(data?.detail)) {
    message = data.detail.map((item) => item.msg || String(item)).join('; ');
  } else if (error?.code === 'ECONNABORTED') {
    message = 'The request timed out. Please check your connection and try again.';
  } else if (!error?.response && error?.request) {
    message = 'Unable to reach the server. Please verify the API service is running.';
  }

  return {
    isNormalized: true,
    status,
    message,
    raw: error,
  };
}

export default api;
