import { API_URL } from "./constants";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields?: Record<string, string[]>,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
};

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(
    new RegExp(`(?:^|; )${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}=([^;]*)`),
  );
  return match ? decodeURIComponent(match[1]) : null;
}

let csrfReady: Promise<void> | null = null;

async function ensureCsrfToken(): Promise<void> {
  if (getCookie("csrftoken")) return;
  csrfReady ??= fetch(`${API_URL}/api/v1/auth/csrf/`, {
    credentials: "include",
  }).then(() => undefined);
  await csrfReady;
}

/**
 * Browser-side API client. Uses cookie sessions (credentials: "include")
 * and echoes the csrftoken cookie as X-CSRFToken on mutations.
 */
export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body } = options;
  const headers: Record<string, string> = {};

  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    await ensureCsrfToken();
    const token = getCookie("csrftoken");
    if (token) headers["X-CSRFToken"] = token;
  }

  const response = await fetch(`${API_URL}${path}`, {
    method,
    credentials: "include",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 204) return undefined as T;

  const data = (await response.json().catch(() => null)) as
    | { code?: string; message?: string; fields?: Record<string, string[]> }
    | null;

  if (!response.ok) {
    throw new ApiError(
      response.status,
      data?.code ?? "request_failed",
      data?.message ?? `Request failed with status ${response.status}`,
      data?.fields,
    );
  }
  return data as T;
}
