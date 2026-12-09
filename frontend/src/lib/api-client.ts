/**
 * Browser-side client. Calls the same-origin proxy, which holds the tokens in httpOnly cookies.
 */

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(message: string, status: number, code = "error", details: unknown = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type RequestOptions = Omit<RequestInit, "body"> & { json?: unknown; form?: FormData };

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { json, form, headers, ...rest } = options;
  const init: RequestInit = { ...rest, credentials: "same-origin", headers: new Headers(headers) };
  if (json !== undefined) {
    init.body = JSON.stringify(json);
    (init.headers as Headers).set("Content-Type", "application/json");
  }
  if (form) init.body = form;

  const response = await fetch(`/api/proxy/${path.replace(/^\//, "")}`, init);
  if (response.status === 204) return undefined as T;

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = data?.error ?? {};
    throw new ApiError(err.message ?? data?.detail ?? "Произошла ошибка. Попробуйте ещё раз.", response.status,
                       err.code ?? "error", err.details ?? null);
  }
  return data as T;
}

export const apiGet = <T,>(path: string) => api<T>(path, { method: "GET" });
export const apiPost = <T,>(path: string, json?: unknown) => api<T>(path, { method: "POST", json: json ?? {} });
export const apiPatch = <T,>(path: string, json: unknown) => api<T>(path, { method: "PATCH", json });
