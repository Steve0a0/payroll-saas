/**
 * Lightweight fetch wrapper for the backend API.
 *
 * - Prepends the API base URL automatically.
 * - Returns typed JSON responses.
 * - Throws a structured ApiError on non-2xx responses.
 * - Injects JWT access token from localStorage.
 * - Attempts silent token refresh on 401.
 */

import { env } from "@/lib/config/env";
import { tokenStore } from "@/lib/auth/tokens";

// ------------------------------------------------------------------ types
export class ApiError extends Error {
  constructor(
    public status: number,
    public statusText: string,
    public body: unknown,
  ) {
    super(`API ${status}: ${statusText}`);
    this.name = "ApiError";
  }
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  /** Query-string params appended to the URL */
  params?: Record<string, string>;
  /** Skip automatic Authorization header injection */
  skipAuth?: boolean;
}

// ------------------------------------------------------------------ helpers

function buildUrl(path: string, params?: Record<string, string>): string {
  const base = `${env.apiBaseUrl}${path.startsWith("/") ? path : `/${path}`}`;
  if (!params) return base;
  const qs = new URLSearchParams(params).toString();
  return qs ? `${base}?${qs}` : base;
}

let isRefreshing = false;
let refreshPromise: Promise<boolean> | null = null;

async function tryRefreshToken(): Promise<boolean> {
  if (isRefreshing && refreshPromise) return refreshPromise;

  isRefreshing = true;
  refreshPromise = (async () => {
    const refresh = tokenStore.getRefresh();
    if (!refresh) return false;

    try {
      const res = await fetch(buildUrl("/api/v1/auth/refresh/"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({ refresh }),
      });

      if (!res.ok) {
        tokenStore.clear();
        return false;
      }

      const data = await res.json();
      tokenStore.setTokens(data.access, data.refresh ?? refresh);
      return true;
    } catch {
      tokenStore.clear();
      return false;
    } finally {
      isRefreshing = false;
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

// ------------------------------------------------------------------ client

async function request<T = unknown>(
  method: string,
  path: string,
  options: RequestOptions = {},
  _retry = false,
): Promise<T> {
  const { body, params, headers: extraHeaders, skipAuth, ...rest } = options;

  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(body !== undefined && { "Content-Type": "application/json" }),
    ...(extraHeaders as Record<string, string>),
  };

  // Inject auth token unless explicitly skipped
  if (!skipAuth) {
    const token = tokenStore.getAccess();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }

  const res = await fetch(buildUrl(path, params), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    ...rest,
  });

  // Attempt silent refresh on 401 (once)
  if (res.status === 401 && !_retry && !skipAuth && tokenStore.hasTokens()) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      return request<T>(method, path, options, true);
    }
  }

  if (!res.ok) {
    let errorBody: unknown;
    try {
      errorBody = await res.json();
    } catch {
      errorBody = await res.text();
    }
    throw new ApiError(res.status, res.statusText, errorBody);
  }

  // 204 No Content — nothing to parse
  if (res.status === 204) return undefined as T;

  return res.json() as Promise<T>;
}

export const api = {
  get: <T = unknown>(path: string, opts?: RequestOptions) =>
    request<T>("GET", path, opts),

  post: <T = unknown>(path: string, opts?: RequestOptions) =>
    request<T>("POST", path, opts),

  put: <T = unknown>(path: string, opts?: RequestOptions) =>
    request<T>("PUT", path, opts),

  patch: <T = unknown>(path: string, opts?: RequestOptions) =>
    request<T>("PATCH", path, opts),

  delete: <T = unknown>(path: string, opts?: RequestOptions) =>
    request<T>("DELETE", path, opts),
} as const;
