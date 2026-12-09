"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useState } from "react";
import { AlertTriangle, BadgeCheck, Briefcase, Gavel, Handshake, LayoutDashboard, LogOut, Plus, Shield, Store } from "lucide-react";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

type NavItem = { href: string; label: string; icon: typeof Store; roles?: string[] };

const NAV: NavItem[] = [
  { href: "/dashboard", label: ru.nav.dashboard, icon: LayoutDashboard },
  { href: "/catalog", label: ru.nav.catalog, icon: Store },
  { href: "/offers", label: ru.nav.offers, icon: Handshake },
  { href: "/deals", label: ru.nav.deals, icon: Briefcase },
  { href: "/listings/mine", label: ru.nav.listings, icon: Store, roles: ["SELLER", "REALTOR"] },
  { href: "/listings/new", label: ru.nav.newListing, icon: Plus, roles: ["SELLER", "REALTOR"] },
  { href: "/professional", label: ruApp.shared.adminSection, icon: Gavel, roles: ["LAWYER", "APPRAISER", "NOTARY"] },
  { href: "/admin/moderation", label: ru.nav.moderation, icon: Shield, roles: ["ADMIN"] },
  { href: "/admin/verification", label: ruApp.verification.navLabel, icon: BadgeCheck, roles: ["ADMIN"] },
  { href: "/admin/professionals", label: ruApp.adminProfessionals.navLabel, icon: Gavel, roles: ["ADMIN"] },
  { href: "/admin/disputes", label: ruApp.adminDisputes.navLabel, icon: AlertTriangle, roles: ["ADMIN"] },
];

/**
 * Navigation is filtered by roles for convenience only. Every API call is still authorised by the backend.
 */
export function AppShell({ roles, userName, children }: { roles: string[]; userName: string; children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  const visible = NAV.filter((item) => !item.roles || item.roles.some((role) => roles.includes(role) || roles.includes("ADMIN")));

  async function logout() {
    setBusy(true);
    await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
    router.push("/login");
    router.refresh();
  }

  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-graphite-200 bg-white md:sticky md:top-0 md:h-screen md:w-64 md:border-b-0 md:border-r">
        <div className="flex items-center justify-between px-5 py-4 md:block md:py-6">
          <Link href="/dashboard" className="text-lg font-semibold tracking-tight text-graphite-900">
            {ru.brand}
          </Link>
          <p className="hidden truncate pt-1 text-xs text-graphite-400 md:block">{userName}</p>
        </div>
        <nav aria-label="Основное меню" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:overflow-visible md:pb-0">
          {visible.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm",
                  active ? "bg-brand-50 font-medium text-brand-700" : "text-graphite-600 hover:bg-graphite-100",
                )}
              >
                <Icon className="h-4 w-4" aria-hidden />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="hidden px-3 pb-4 pt-6 md:block">
          <Button variant="ghost" size="sm" className="w-full justify-start" onClick={logout} loading={busy}>
            <LogOut className="h-4 w-4" aria-hidden />
            {ru.nav.logout}
          </Button>
        </div>
      </aside>
      <main className="flex-1 px-4 py-6 md:px-10 md:py-10">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
