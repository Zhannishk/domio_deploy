import { NextRequest, NextResponse } from "next/server";
import { ACCESS_COOKIE, REFRESH_COOKIE, cookieOptions, readSessionTokens } from "@/lib/session";
import { API_INTERNAL_URL } from "@/lib/backend";

export const dynamic = "force-dynamic";

/** Refreshes the access token and returns the user to `next`. Used when the access cookie has expired. */
export async function GET(req: NextRequest) {
  const next = req.nextUrl.searchParams.get("next") ?? "/dashboard";
  const safeNext = next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
  const tokens = await readSessionTokens();
  if (!tokens.refresh) return NextResponse.redirect(new URL("/login", req.url));

  const upstream = await fetch(`${API_INTERNAL_URL.replace(/\/$/, "")}/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: tokens.refresh }),
    cache: "no-store",
  });
  if (!upstream.ok) {
    const failed = NextResponse.redirect(new URL("/login", req.url));
    failed.cookies.set(ACCESS_COOKIE, "", { ...cookieOptions, maxAge: 0 });
    failed.cookies.set(REFRESH_COOKIE, "", { ...cookieOptions, maxAge: 0 });
    return failed;
  }
  const data = (await upstream.json()) as { access: string; refresh?: string };
  const response = NextResponse.redirect(new URL(safeNext, req.url));
  response.cookies.set(ACCESS_COOKIE, data.access, { ...cookieOptions, maxAge: 60 * 15 });
  response.cookies.set(REFRESH_COOKIE, data.refresh ?? tokens.refresh, { ...cookieOptions, maxAge: 60 * 60 * 24 * 7 });
  return response;
}
