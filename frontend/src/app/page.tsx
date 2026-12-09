import Link from "next/link";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { Button } from "@/components/ui/button";

const L = ruApp.shared.landing;

const PILLARS = [
  { title: L.verifiedTitle, text: L.verifiedText },
  { title: L.transparentTitle, text: L.transparentText },
  { title: L.specialistsTitle, text: L.specialistsText },
];

export default function LandingPage() {
  return (
    <main>
      <section className="mx-auto max-w-6xl px-4 pb-16 pt-20 md:px-8 md:pt-28">
        <p className="text-sm font-medium text-brand-700">
          {ru.brand} · {L.cityTag}
        </p>
        <h1 className="mt-4 max-w-3xl text-4xl font-semibold tracking-tight text-graphite-900 md:text-5xl">{ru.catalog.title}</h1>
        <p className="mt-5 max-w-2xl text-base leading-relaxed text-graphite-600">{L.subtitle}</p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link href="/catalog">
            <Button size="md">{L.ctaCatalog}</Button>
          </Link>
          <Link href="/register">
            <Button variant="secondary" size="md">
              {L.ctaRegister}
            </Button>
          </Link>
        </div>
      </section>

      <section className="border-t border-graphite-200 bg-white">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-16 md:grid-cols-3 md:px-8">
          {PILLARS.map((pillar) => (
            <div key={pillar.title} className="space-y-2">
              <h2 className="text-base font-semibold text-graphite-900">{pillar.title}</h2>
              <p className="text-sm leading-relaxed text-graphite-600">{pillar.text}</p>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
