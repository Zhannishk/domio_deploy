import Link from "next/link";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { backendJson } from "@/lib/backend";
import { PublicProfessional } from "@/lib/types";
import { EmptyState } from "@/components/ui/states";

export const revalidate = 60;

export default async function ProfessionalsCatalogPage() {
  // The catalog endpoint is public and unpaginated. Only verified professionals are returned.
  const items = await backendJson<PublicProfessional[]>("professionals/");

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-4 py-10 md:px-8">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.catalog.professionalsTitle}</h1>
        <p className="text-sm text-graphite-600">{ruApp.catalog.professionalsHint}</p>
      </header>

      {items.length === 0 ? <EmptyState title={ruApp.catalog.professionalsEmpty} /> : null}

      <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {items.map((p) => (
          <li key={p.id}>
            <Link href={`/professionals/${p.id}`} className="block h-full space-y-2 rounded-xl border border-graphite-200 bg-white p-5 shadow-card hover:border-brand-200">
              <p className="font-medium text-graphite-900">{p.display_name}</p>
              <p className="text-sm text-graphite-600">{ruApp.professional.categories[p.category] ?? p.category}</p>
              {p.specializations ? <p className="text-xs text-graphite-500">{p.specializations}</p> : null}
              <p className="text-xs text-graphite-400">
                {p.city}
                {p.experience_years != null ? ` · ${ruApp.catalog.experience} ${p.experience_years} ${ruApp.catalog.years}` : ""}
              </p>
            </Link>
          </li>
        ))}
      </ul>

      <p className="text-xs text-graphite-400">
        <Link href="/" className="hover:underline">{ru.brand}</Link>
      </p>
    </main>
  );
}
