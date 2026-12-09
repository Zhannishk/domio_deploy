/**
 * The backend returns signed file links as relative paths (for example /api/v1/files/signed/?token=...).
 * Images load directly from the browser, outside the same-origin proxy, so the API origin is added here.
 */
const API_ORIGIN = new URL(process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1").origin;

export function mediaUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  return url.startsWith("/") ? `${API_ORIGIN}${url}` : url;
}
