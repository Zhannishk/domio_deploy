import { AppShell } from "@/components/app-shell";
import { requireUser } from "@/lib/current-user";

export const dynamic = "force-dynamic";

export default async function ProtectedLayout({ children }: { children: React.ReactNode }) {
  const user = await requireUser();
  return (
    <AppShell roles={user.roles} userName={user.full_name || user.email}>
      {children}
    </AppShell>
  );
}
