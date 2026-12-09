"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";

export type Me = { id: string; email: string; full_name: string; roles: string[] };

/** Current user as seen by the backend. Role checks in the UI only choose what to show. */
export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: () => api<Me>("auth/me/"), staleTime: 60_000 });
}
