import { API_BASE } from '@/lib/constants';
import { ApiError, parseRetryAfter, toProblem } from './errors';
import type { LoginResponse, User } from './types';

type QueryValue = string | number | boolean | null | undefined | string[];

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  query?: Record<string, QueryValue>;
  body?: unknown;
  /** Trả Response thô (tải tệp) */
  raw?: boolean;
  signal?: AbortSignal;
}

interface AuthState {
  accessToken: string | null;
  onSessionExpired: () => void;
  onRefreshed: (user: User) => void;
}

/** Access token chỉ giữ trong bộ nhớ (không localStorage) – refresh qua cookie HttpOnly */
const auth: AuthState = {
  accessToken: null,
  onSessionExpired: () => undefined,
  onRefreshed: () => undefined,
};

export function setAccessToken(token: string | null): void {
  auth.accessToken = token;
}

export function getAccessToken(): string | null {
  return auth.accessToken;
}

export function configureAuthHandlers(handlers: Pick<AuthState, 'onSessionExpired' | 'onRefreshed'>): void {
  auth.onSessionExpired = handlers.onSessionExpired;
  auth.onRefreshed = handlers.onRefreshed;
}

export function buildQuery(query?: Record<string, QueryValue>): string {
  if (!query) return '';
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === '') continue;
    if (Array.isArray(value)) {
      if (value.length > 0) params.set(key, value.join(','));
      continue;
    }
    params.set(key, String(value));
  }
  const s = params.toString();
  return s ? `?${s}` : '';
}

let refreshInFlight: Promise<LoginResponse | null> | null = null;

/** Gọi /auth/refresh một lần (gộp các yêu cầu đồng thời) */
export function refreshSession(): Promise<LoginResponse | null> {
  if (!refreshInFlight) {
    refreshInFlight = fetch(`${API_BASE}/auth/refresh`, { method: 'POST', credentials: 'include' })
      .then(async (res) => {
        if (!res.ok) return null;
        const data = (await res.json()) as LoginResponse;
        setAccessToken(data.accessToken);
        auth.onRefreshed(data.user);
        return data;
      })
      .catch(() => null)
      .finally(() => {
        refreshInFlight = null;
      });
  }
  return refreshInFlight;
}

function send(path: string, opts: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (auth.accessToken) headers.Authorization = `Bearer ${auth.accessToken}`;
  let body: BodyInit | undefined;
  if (opts.body instanceof FormData) {
    body = opts.body;
  } else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.body);
  }
  return fetch(`${API_BASE}${path}${buildQuery(opts.query)}`, {
    method: opts.method ?? 'GET',
    headers,
    body,
    credentials: 'include',
    signal: opts.signal,
  });
}

async function toApiError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  return new ApiError(toProblem(res.status, body), parseRetryAfter(res.headers.get('Retry-After')));
}

const NO_REFRESH_PATHS = ['/auth/login', '/auth/refresh', '/auth/logout'];

export async function apiRequest<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  let res: Response;
  try {
    res = await send(path, opts);
    if (res.status === 401 && !NO_REFRESH_PATHS.includes(path)) {
      const refreshed = await refreshSession();
      if (!refreshed) {
        auth.onSessionExpired();
        throw await toApiError(res);
      }
      res = await send(path, opts);
    }
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError({ code: 'NETWORK_ERROR', status: 0, message: '' });
  }
  if (!res.ok) {
    const error = await toApiError(res);
    if (res.status === 401 && !NO_REFRESH_PATHS.includes(path)) auth.onSessionExpired();
    throw error;
  }
  if (opts.raw) return res as unknown as T;
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export const api = {
  get: <T>(path: string, query?: RequestOptions['query'], signal?: AbortSignal) =>
    apiRequest<T>(path, { query, signal }),
  post: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: 'POST', body }),
  put: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: 'PUT', body }),
  patch: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: 'PATCH', body }),
  delete: <T>(path: string) => apiRequest<T>(path, { method: 'DELETE' }),
};
