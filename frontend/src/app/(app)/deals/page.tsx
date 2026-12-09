"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api } from "@/lib/api-client";
import { formatDate } from "@/lib/format";
import { useMe } from "@/lib/use-me";
import { Deal, Page, unwrapList } from "@/lib/types";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";

export default function DealsPage() {
  const me = useMe();
  const deals = useQuery({
    queryKey: ["deals"],
    queryFn: async () => unwrapList(await api<Page<Deal> | Deal[]>("deals/")),
  });

  if (deals.isLoading || me.isLoading) return <LoadingState />;
  if (deals.isError) return <ErrorState message={deals.error.message} onRetry={() => deals.refetch()} />;
  const items = deals.data ?? [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.deals.title}</h1>
      {items.length === 0 ? <EmptyState title={ruApp.deals.empty} /> : null}
      <ul className="space-y-3">
        {items.map((deal) => {
          const counterparty = me.data?.id === deal.buyer.id ? deal.seller : deal.buyer;
          return (
            <li key={deal.id}>
              <Link
                href={`/deals/${deal.id}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card hover:border-brand-200"
              >
                <div className="space-y-1">
                  <p className="font-medium text-graphite-900">
                    {ruApp.deals.counterparty}: {counterparty.full_name || counterparty.email}
                  </p>
                  <p className="text-xs text-graphite-500">
                    {ruApp.deals.created} {formatDate(deal.created_at)}
                  </p>
                </div>
                <StatusBadge status={deal.status} />
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
