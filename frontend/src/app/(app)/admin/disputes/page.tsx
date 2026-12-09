"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { Deal, Page, unwrapList } from "@/lib/types";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.adminDisputes.loadFailed;
}

export default function AdminDisputesPage() {
  const disputes = useQuery({
    queryKey: ["admin-disputes"],
    queryFn: () => api<Page<Deal> | Deal[]>("admin-api/deals/?status=DISPUTED").then(unwrapList),
  });

  if (disputes.isLoading) return <LoadingState />;
  if (disputes.isError) {
    return <ErrorState message={errorText(disputes.error)} onRetry={() => disputes.refetch()} />;
  }

  const items = disputes.data ?? [];

  return (
    <section className="space-y-6">
      <h1 className="text-xl font-semibold text-graphite-900">{ruApp.adminDisputes.title}</h1>
      {items.length === 0 ? <EmptyState title={ruApp.adminDisputes.empty} /> : null}
      <ul className="space-y-3">
        {items.map((deal) => (
          <li key={deal.id} className="space-y-2 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs text-graphite-500">{ruApp.adminDisputes.parties}</p>
                <p className="text-sm font-medium text-graphite-900">
                  {deal.buyer.full_name} → {deal.seller.full_name}
                </p>
              </div>
              <Link
                href={`/deals/${deal.id}`}
                className="text-sm font-medium text-graphite-900 underline underline-offset-4"
              >
                {ruApp.adminDisputes.open}
              </Link>
            </div>
            {deal.dispute_reason ? (
              <p className="text-sm text-graphite-700">
                <span className="font-medium">{ruApp.adminDisputes.reason}:</span> {deal.dispute_reason}
              </p>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
