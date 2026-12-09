import "server-only";
import { redirect } from "next/navigation";
import { backendJson } from "@/lib/backend";
import { readSessionTokens } from "@/lib/session";

export type CurrentUser = {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  roles: string[];
  is_active: boolean;
};

/**
 * Loads the signed-in user on the server. Redirects to login when there is no session,
 * and to the refresh route when only the refresh cookie remains.
 */
export async function requireUser(): Promise<CurrentUser> {
  const tokens = await readSessionTokens();
  if (!tokens.access) {
    if (tokens.refresh) redirect("/api/session/refresh?next=/dashboard");
    redirect("/login");
  }
  try {
    return await backendJson<CurrentUser>("auth/me/", {}, tokens.access);
  } catch {
    redirect("/login");
  }
}

export function hasRole(user: CurrentUser, role: string) {
  return user.roles.includes(role) || user.roles.includes("ADMIN");
}
