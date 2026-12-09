/**
 * Server-side client for the Django REST API. Used by route handlers and server components only.
 * The browser never calls the backend directly; it calls /api/proxy/* on this app.
 */

export const API_INTERNAL_URL =
  process.env.API_INTERNAL_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export type ApiErrorBody = {
  error?: { code?: string; message?: string; details?: unknown };
  detail?: string;
};

export async function backendFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const url = `${API_INTERNAL_URL.replace(/\/$/, "")}/${path.replace(/^\//, "")}`;
  return fetch(url, { cache: "no-store", ...init });
}

export async function backendJson<T>(path: string, init: RequestInit = {}, accessToken?: string | null): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await backendFetch(path, { ...init, headers });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    throw new Error(body.error?.message ?? body.detail ?? `Ошибка ${response.status}`);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
