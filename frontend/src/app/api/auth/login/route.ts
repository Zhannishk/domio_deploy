import { NextRequest, NextResponse } from "next/server";
import { ACCESS_COOKIE, REFRESH_COOKIE, cookieOptions } from "@/lib/session";
import { API_INTERNAL_URL } from "@/lib/backend";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  const payload = await req.json().catch(() => null);
  if (!payload || typeof payload.email !== "string" || typeof payload.password !== "string") {
    return NextResponse.json({ error: { code: "validation_error", message: "Укажите email и пароль." } }, { status: 400 });
  }
  const upstream = await fetch(`${API_INTERNAL_URL.replace(/\/$/, "")}/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: payload.email, password: payload.password }),
    cache: "no-store",
  });
  const data = await upstream.json().catch(() => ({}));
  if (!upstream.ok) {
    return NextResponse.json(
      { error: { code: "invalid_credentials", message: "Неверный email или пароль." } },
      { status: upstream.status === 401 ? 401 : upstream.status },
    );
  }
  const response = NextResponse.json({ user: data.user });
  response.cookies.set(ACCESS_COOKIE, data.access, { ...cookieOptions, maxAge: 60 * 15 });
  response.cookies.set(REFRESH_COOKIE, data.refresh, { ...cookieOptions, maxAge: 60 * 60 * 24 * 7 });
  return response;
}
