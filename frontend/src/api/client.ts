const API_BASE = "/api/v1";

const ACCESS_KEY = "edc.access_token";
const REFRESH_KEY = "edc.refresh_token";

export const SESSION_EXPIRED_EVENT = "edc:session-expired";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export const tokenStore = {
  access: () => localStorage.getItem(ACCESS_KEY),
  refresh: () => localStorage.getItem(REFRESH_KEY),
  set(access: string, refresh: string) {
    localStorage.setItem(ACCESS_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

interface FastApiValidationError {
  loc?: (string | number)[];
  msg?: string;
}

function toApiError(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail;

  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const envelope = detail as { code?: string; message?: string };
    return new ApiError(
      status,
      envelope.code ?? `http.${status}`,
      envelope.message ?? "The request could not be completed.",
    );
  }

  if (Array.isArray(detail)) {
    const first = detail[0] as FastApiValidationError | undefined;
    const field = first?.loc?.filter((part) => part !== "body").join(".");
    const message = first?.msg ?? "The request was rejected.";
    return new ApiError(
      status,
      "request.invalid",
      field ? `${field}: ${message}` : message,
    );
  }

  if (typeof detail === "string") {
    return new ApiError(status, `http.${status}`, detail);
  }

  return new ApiError(status, `http.${status}`, "The request could not be completed.");
}

let refreshInFlight: Promise<boolean> | null = null;

async function refreshSession(): Promise<boolean> {
  const refreshToken = tokenStore.refresh();
  if (!refreshToken) return false;

  const response = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });

  if (!response.ok) return false;

  const data = (await response.json()) as { access_token: string; refresh_token: string };
  tokenStore.set(data.access_token, data.refresh_token);
  return true;
}

function ensureRefresh(): Promise<boolean> {
  refreshInFlight ??= refreshSession().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  const access = tokenStore.access();
  if (access) headers.set("Authorization", `Bearer ${access}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return fetch(`${API_BASE}${path}`, { ...init, headers });
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response = await send(path, init);

  if (response.status === 401 && tokenStore.refresh()) {
    const refreshed = await ensureRefresh();
    if (refreshed) {
      response = await send(path, init);
    } else {
      tokenStore.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }

  if (!response.ok) {
    throw toApiError(response.status, body);
  }

  return body as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined }),
  patch: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  delete: (path: string) => request<void>(path, { method: "DELETE" }),
};

/** Multipart upload with the same bearer/refresh handling as JSON calls. */
export async function postForm<T>(path: string, form: FormData): Promise<T> {
  let response = await send(path, { method: "POST", body: form });

  if (response.status === 401 && tokenStore.refresh()) {
    const refreshed = await ensureRefresh();
    if (refreshed) {
      response = await send(path, { method: "POST", body: form });
    } else {
      tokenStore.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
  }

  const text = await response.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  if (!response.ok) {
    throw toApiError(response.status, body);
  }
  return body as T;
}

/**
 * Fetch a binary resource with the same bearer/refresh handling as JSON calls.
 * Used for evidence snapshots, which must not be exposed through a bare <img src>
 * because the API requires an Authorization header.
 */
export async function getBlob(path: string): Promise<Blob> {
  let response = await send(path, {});

  if (response.status === 401 && tokenStore.refresh()) {
    const refreshed = await ensureRefresh();
    if (!refreshed) {
      tokenStore.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    } else {
      response = await send(path, {});
    }
  }

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    throw toApiError(response.status, body);
  }

  return response.blob();
}

export function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}
