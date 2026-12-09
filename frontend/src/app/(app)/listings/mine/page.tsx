"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import { ListingSummary, Page, unwrapList } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";

export default function MyListingsPage() {
  const listings = useQuery({
    queryKey: ["listings-mine"],
    queryFn: async () => unwrapList(await api<Page<ListingSummary> | ListingSummary[]>("listings/mine/")),
  });

  if (listings.isLoading) return <LoadingState />;
  if (listings.isError) {
    return <ErrorState message={(listings.error as ApiError).message} onRetry={() => listings.refetch()} />;
  }
  const items = listings.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.listings.mineTitle}</h1>
        <Link href="/listings/new">
          <Button>{ruApp.listings.create}</Button>
        </Link>
      </div>
      {items.length === 0 ? <EmptyState title={ruApp.listings.mineEmpty} /> : null}
      <ul className="grid gap-4 md:grid-cols-2">
        {items.map((l) => (
          <li key={l.id} className="space-y-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-medium text-graphite-900">{l.property.address}</p>
                <p className="text-sm text-graphite-600">
                  {l.property.district}, {l.property.city}
                </p>
              </div>
              <StatusBadge status={l.status} />
            </div>
            <p className="text-sm font-medium text-graphite-900">{formatMoney(l.price, l.currency)}</p>
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <StatusBadge status={l.verification_status} />
              <Link href={`/listings/${l.id}/edit`} className="text-brand-700 hover:underline">
                {ruApp.listings.edit}
              </Link>
              <Link href={`/listings/${l.id}`} className="text-graphite-500 hover:underline">
                {ru.nav.catalog}
              </Link>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
