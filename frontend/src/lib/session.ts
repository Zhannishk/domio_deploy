import "server-only";
import { cookies } from "next/headers";

export const ACCESS_COOKIE = "domio_access";
export const REFRESH_COOKIE = "domio_refresh";

const isProd = process.env.NODE_ENV === "production";

export const cookieOptions = {
  httpOnly: true,
  secure: isProd,
  sameSite: "lax" as const,
  path: "/",
};

/** Tokens live in httpOnly cookies only. Browser JavaScript cannot read them. */
export async function readSessionTokens() {
  const store = await cookies();
  return {
    access: store.get(ACCESS_COOKIE)?.value ?? null,
    refresh: store.get(REFRESH_COOKIE)?.value ?? null,
  };
}

export async function hasSession(): Promise<boolean> {
  const { access, refresh } = await readSessionTokens();
  return Boolean(access || refresh);
}
