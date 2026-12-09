import Link from "next/link";
import { notFound } from "next/navigation";
import { ruApp } from "@/i18n/ru-app";
import { backendFetch } from "@/lib/backend";
import { PublicProfessional } from "@/lib/types";

export default async function ProfessionalPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const response = await backendFetch(`professionals/${id}/`);
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error(ruApp.shared.profileLoadFailed);
  const p = (await response.json()) as PublicProfessional;

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-10 md:px-8">
      <Link href="/professionals" className="text-sm text-graphite-500 hover:text-graphite-800">
        ← {ruApp.catalog.back}
      </Link>
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{p.display_name}</h1>
        <p className="text-sm text-graphite-600">{ruApp.professional.categories[p.category] ?? p.category}</p>
        <p className="text-sm text-graphite-500">{p.city}</p>
      </header>
      {p.specializations ? <p className="text-sm text-graphite-700">{p.specializations}</p> : null}
      {p.description ? <p className="whitespace-pre-line text-sm leading-relaxed text-graphite-700">{p.description}</p> : null}
      {p.experience_years != null ? (
        <p className="text-sm text-graphite-600">
          {ruApp.catalog.experience}: {p.experience_years} {ruApp.catalog.years}
        </p>
      ) : null}
      {p.contact_phone || p.contact_email ? (
        <section className="space-y-1 rounded-xl border border-graphite-200 bg-white p-5 shadow-card text-sm">
          <p className="font-medium text-graphite-900">{ruApp.catalog.contact}</p>
          {p.contact_phone ? <p className="text-graphite-700">{p.contact_phone}</p> : null}
          {p.contact_email ? <p className="text-graphite-700">{p.contact_email}</p> : null}
        </section>
      ) : null}
    </main>
  );
}
