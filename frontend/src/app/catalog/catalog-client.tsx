"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { PropertyCard, type ListingSummary } from "@/components/listings/property-card";

type Page = { count: number; next: string | null; previous: string | null; results: ListingSummary[] };

type Filters = {
  q: string;
  rooms_min: string;
  rooms_max: string;
  price_min: string;
  price_max: string;
  verified_only: boolean;
  ordering: string;
  page: number;
};

const EMPTY: Filters = { q: "", rooms_min: "", rooms_max: "", price_min: "", price_max: "", verified_only: false, ordering: "-published_at", page: 1 };

function toQuery(f: Filters): string {
  const params = new URLSearchParams();
  Object.entries(f).forEach(([key, value]) => {
    if (value === "" || value === false || value === undefined) return;
    params.set(key, String(value));
  });
  return params.toString();
}

/** The "from" value must not be above the "to" value. Returns an error text or null. */
function rangeError(f: Filters): string | null {
  const pairs: [string, string][] = [
    [f.rooms_min, f.rooms_max],
    [f.price_min, f.price_max],
  ];
  const invalid = pairs.some(([low, high]) => low !== "" && high !== "" && Number(low) > Number(high));
  return invalid ? ruApp.listings.rangeInvalid : null;
}

export function CatalogClient() {
  const [draft, setDraft] = useState<Filters>(EMPTY);
  const [applied, setApplied] = useState<Filters>(EMPTY);

  const query = useQuery({
    queryKey: ["listings", applied],
    queryFn: () => api<Page>(`listings/?${toQuery(applied)}`),
  });

  const draftError = rangeError(draft);

  function apply(e: React.FormEvent) {
    e.preventDefault();
    if (rangeError(draft)) return;
    setApplied({ ...draft, page: 1 });
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[260px_1fr]">
      <form onSubmit={apply} className="h-fit space-y-4 rounded-xl border border-graphite-200 bg-white p-5 shadow-card" aria-label={ru.catalog.filters}>
        <h2 className="text-sm font-semibold text-graphite-900">{ru.catalog.filters}</h2>
        <Field label={ru.catalog.search} htmlFor="q">
          <Input id="q" value={draft.q} onChange={(e) => setDraft({ ...draft, q: e.target.value })} />
        </Field>
        <Field label={ru.catalog.rooms} htmlFor="rooms_min">
          <div className="grid grid-cols-2 gap-2">
            <Select id="rooms_min" value={draft.rooms_min} onChange={(e) => setDraft({ ...draft, rooms_min: e.target.value })}>
              <option value="">{ruApp.shared.roomsFrom}</option>
              {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
            </Select>
            <Select aria-label={ruApp.shared.roomsToLabel} value={draft.rooms_max} onChange={(e) => setDraft({ ...draft, rooms_max: e.target.value })}>
              <option value="">{ruApp.shared.roomsTo}</option>
              {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
            </Select>
          </div>
        </Field>
        <Field label={ru.catalog.priceMin} htmlFor="price_min">
          <Input id="price_min" inputMode="numeric" value={draft.price_min} onChange={(e) => setDraft({ ...draft, price_min: e.target.value.replace(/\D/g, "") })} />
        </Field>
        <Field label={ru.catalog.priceMax} htmlFor="price_max">
          <Input id="price_max" inputMode="numeric" value={draft.price_max} onChange={(e) => setDraft({ ...draft, price_max: e.target.value.replace(/\D/g, "") })} />
        </Field>
        <label className="flex items-center gap-2 text-sm text-graphite-800">
          <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={draft.verified_only} onChange={(e) => setDraft({ ...draft, verified_only: e.target.checked })} />
          {ru.catalog.verifiedOnly}
        </label>
        {draftError ? <p role="alert" className="text-sm text-red-600">{draftError}</p> : null}
        <div className="flex gap-2 pt-2">
          <Button type="submit" className="flex-1" disabled={!!draftError}>{ru.catalog.apply}</Button>
          <Button type="button" variant="secondary" onClick={() => { setDraft(EMPTY); setApplied(EMPTY); }}>{ru.catalog.reset}</Button>
        </div>
      </form>

      <section aria-label={ru.catalog.title} className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ru.catalog.title}</h1>
          <Field label={ru.catalog.sortPrice} htmlFor="ordering">
            <Select id="ordering" value={applied.ordering} onChange={(e) => setApplied({ ...applied, ordering: e.target.value, page: 1 })}>
              <option value="-published_at">{ru.catalog.sortNewest}</option>
              <option value="price">{ru.catalog.sortPrice} ↑</option>
              <option value="-price">{ru.catalog.sortPrice} ↓</option>
            </Select>
          </Field>
        </div>

        {query.isLoading ? <LoadingState /> : null}
        {query.isError ? <ErrorState message={(query.error as Error).message} onRetry={() => query.refetch()} /> : null}
        {query.data && query.data.results.length === 0 ? <EmptyState description={ru.catalog.empty} /> : null}
        {query.data && query.data.results.length > 0 ? (
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {query.data.results.map((listing) => <PropertyCard key={listing.id} listing={listing} />)}
          </div>
        ) : null}

        {query.data && (query.data.next || query.data.previous) ? (
          <div className="flex justify-center gap-3">
            <Button variant="secondary" disabled={!query.data.previous} onClick={() => setApplied({ ...applied, page: applied.page - 1 })}>←</Button>
            <Button variant="secondary" disabled={!query.data.next} onClick={() => setApplied({ ...applied, page: applied.page + 1 })}>→</Button>
          </div>
        ) : null}
      </section>
    </div>
  );
}
