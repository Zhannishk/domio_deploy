import { NextRequest, NextResponse } from "next/server";
import { ACCESS_COOKIE, REFRESH_COOKIE, cookieOptions, readSessionTokens } from "@/lib/session";
import { API_INTERNAL_URL } from "@/lib/backend";

export const dynamic = "force-dynamic";

const ALLOWED_METHODS = new Set(["GET", "POST", "PUT", "PATCH", "DELETE"]);

type Ctx = { params: Promise<{ path: string[] }> };

/**
 * Forwards /api/proxy/<path> to the Django API at /api/v1/<path>.
 * Adds the access token from the httpOnly cookie. On 401, refreshes once and retries.
 */
async function forward(req: NextRequest, ctx: Ctx) {
  if (!ALLOWED_METHODS.has(req.method)) {
    return NextResponse.json({ error: { code: "method_not_allowed", message: "Метод не поддерживается." } }, { status: 405 });
  }
  const { path } = await ctx.params;
  if (path.some((segment) => segment === ".." || segment.includes("\\"))) {
    return NextResponse.json({ error: { code: "bad_path", message: "Недопустимый путь." } }, { status: 400 });
  }

  const target = `${API_INTERNAL_URL.replace(/\/$/, "")}/${path.join("/")}/${req.nextUrl.search}`;
  const tokens = await readSessionTokens();
  const body = req.method === "GET" || req.method === "DELETE" ? undefined : await req.arrayBuffer();
  const contentType = req.headers.get("content-type") ?? undefined;

  const send = (access: string | null) => {
    const headers = new Headers();
    if (contentType) headers.set("Content-Type", contentType);
    if (access) headers.set("Authorization", `Bearer ${access}`);
    return fetch(target, { method: req.method, headers, body, cache: "no-store" });
  };

  let upstream = await send(tokens.access);
  let refreshedAccess: string | null = null;
  let refreshedRefresh: string | null = null;

  if (upstream.status === 401 && tokens.refresh) {
    const refreshed = await fetch(`${API_INTERNAL_URL.replace(/\/$/, "")}/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: tokens.refresh }),
      cache: "no-store",
    });
    if (refreshed.ok) {
      const data = (await refreshed.json()) as { access: string; refresh?: string };
      refreshedAccess = data.access;
      refreshedRefresh = data.refresh ?? tokens.refresh;
      upstream = await send(refreshedAccess);
    }
  }

  const responseBody = upstream.status === 204 ? null : await upstream.arrayBuffer();
  const response = new NextResponse(responseBody, {
    status: upstream.status,
    headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" },
  });

  if (refreshedAccess && refreshedRefresh) {
    response.cookies.set(ACCESS_COOKIE, refreshedAccess, { ...cookieOptions, maxAge: 60 * 15 });
    response.cookies.set(REFRESH_COOKIE, refreshedRefresh, { ...cookieOptions, maxAge: 60 * 60 * 24 * 7 });
  }
  return response;
}

export async function GET(req: NextRequest, ctx: Ctx) {
  return forward(req, ctx);
}
export async function POST(req: NextRequest, ctx: Ctx) {
  return forward(req, ctx);
}
export async function PUT(req: NextRequest, ctx: Ctx) {
  return forward(req, ctx);
}
export async function PATCH(req: NextRequest, ctx: Ctx) {
  return forward(req, ctx);
}
export async function DELETE(req: NextRequest, ctx: Ctx) {
  return forward(req, ctx);
}
