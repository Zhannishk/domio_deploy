import Link from "next/link";
import { ruApp } from "@/i18n/ru-app";
import { requireUser, hasRole } from "@/lib/current-user";

export default async function DashboardPage() {
  const user = await requireUser();

  const cards = [
    { href: "/catalog", title: ruApp.dashboard.catalog, text: ruApp.dashboard.catalogHint, show: true },
    { href: "/offers", title: ruApp.dashboard.offers, text: ruApp.dashboard.offersHint, show: true },
    {
      href: "/listings/mine",
      title: ruApp.dashboard.listings,
      text: ruApp.dashboard.listingsHint,
      show: hasRole(user, "SELLER") || hasRole(user, "REALTOR"),
    },
    {
      href: "/professional",
      title: ruApp.dashboard.professional,
      text: ruApp.dashboard.professionalHint,
      show: true,
    },
    { href: "/admin/moderation", title: ruApp.dashboard.moderation, text: ruApp.dashboard.moderationHint, show: hasRole(user, "ADMIN") },
    { href: "/admin/verification", title: ruApp.verification.navLabel, text: ruApp.verification.hint, show: hasRole(user, "ADMIN") },
    { href: "/admin/professionals", title: ruApp.adminProfessionals.navLabel, text: ruApp.adminProfessionals.hint, show: hasRole(user, "ADMIN") },
  ].filter((c) => c.show);

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">
        {ruApp.dashboard.greeting}, {user.full_name || user.email}
      </h1>
      <div className="grid gap-4 md:grid-cols-2">
        {cards.map((card) => (
          <Link key={card.href} href={card.href} className="rounded-xl border border-graphite-200 bg-white p-6 shadow-card hover:border-brand-200">
            <p className="font-medium text-graphite-900">{card.title}</p>
            <p className="mt-1 text-sm text-graphite-600">{card.text}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
