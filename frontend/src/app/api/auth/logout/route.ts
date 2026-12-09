import { NextResponse } from "next/server";
import { ACCESS_COOKIE, REFRESH_COOKIE, cookieOptions, readSessionTokens } from "@/lib/session";
import { API_INTERNAL_URL } from "@/lib/backend";

export const dynamic = "force-dynamic";

export async function POST() {
  const tokens = await readSessionTokens();
  if (tokens.refresh && tokens.access) {
    // Blacklist the refresh token on the server. Failure here must not block the local logout.
    await fetch(`${API_INTERNAL_URL.replace(/\/$/, "")}/auth/logout/`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${tokens.access}` },
      body: JSON.stringify({ refresh: tokens.refresh }),
      cache: "no-store",
    }).catch(() => undefined);
  }
  const response = NextResponse.json({ ok: true });
  response.cookies.set(ACCESS_COOKIE, "", { ...cookieOptions, maxAge: 0 });
  response.cookies.set(REFRESH_COOKIE, "", { ...cookieOptions, maxAge: 0 });
  return response;
}
