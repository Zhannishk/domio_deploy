"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { formatDateTime, formatMoney } from "@/lib/format";
import { useMe } from "@/lib/use-me";
import { DealRequest, Page, unwrapList } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { ListingFullCard } from "@/components/listings/listing-full-card";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";

type Tab = "mine" | "received";

export default function OffersPage() {
  const me = useMe();
  const roles = me.data?.roles ?? [];
  const canSell = roles.includes("SELLER") || roles.includes("REALTOR") || roles.includes("ADMIN");
  const isBuyer = roles.includes("BUYER");
  const [tab, setTab] = useState<Tab>(isBuyer ? "mine" : "received");

  if (me.isLoading) return <LoadingState />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.offers.title}</h1>
      {isBuyer && canSell ? (
        <nav className="flex gap-1 border-b border-graphite-200">
          <TabButton active={tab === "mine"} onClick={() => setTab("mine")}>{ruApp.offers.mine}</TabButton>
          <TabButton active={tab === "received"} onClick={() => setTab("received")}>{ruApp.offers.received}</TabButton>
        </nav>
      ) : null}
      {tab === "mine" && isBuyer ? <MyOffers /> : null}
      {tab === "received" && canSell ? <ReceivedOffers /> : null}
      {!isBuyer && !canSell ? <EmptyState title={ruApp.offers.empty} /> : null}
    </div>
  );
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      className={`border-b-2 px-3 py-2 text-sm ${active ? "border-brand-600 font-medium text-brand-700" : "border-transparent text-graphite-500"}`}
    >
      {children}
    </button>
  );
}

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

function MyOffers() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const offers = useQuery({
    queryKey: ["offers", "mine"],
    queryFn: async () => unwrapList(await api<Page<DealRequest> | DealRequest[]>("offers/mine/")),
  });
  const withdraw = useMutation({
    mutationFn: (id: string) => api(`offers/${id}/withdraw/`, { method: "POST", json: {} }),
    onSuccess: () => {
      toast.success(ruApp.offers.withdrawn);
      queryClient.invalidateQueries({ queryKey: ["offers"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (offers.isLoading) return <LoadingState />;
  if (offers.isError) return <ErrorState message={errorText(offers.error)} onRetry={() => offers.refetch()} />;
  const items = offers.data ?? [];
  if (items.length === 0) return <EmptyState title={ruApp.offers.empty} />;

  return (
    <ul className="space-y-3">
      {items.map((offer) => (
        <li key={offer.id} className="space-y-4 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
          <ListingFullCard listing={offer.listing} />
          <div className="flex flex-wrap items-center justify-between gap-4 border-t border-graphite-100 pt-4">
            <div className="space-y-1">
              <p className="text-sm text-graphite-600">
                {ruApp.offers.price}: {formatMoney(offer.proposed_price)}
              </p>
              <p className="text-xs text-graphite-500">
                {formatDateTime(offer.created_at)}
                {offer.expires_at ? ` · ${ruApp.offers.expires} ${formatDateTime(offer.expires_at)}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge status={offer.status} />
              {offer.deal ? (
                <Link href={`/deals/${offer.deal}`} className="text-sm text-brand-700 hover:underline">
                  {ruApp.deals.openRoom}
                </Link>
              ) : null}
              {offer.status === "PENDING_SELLER" ? (
                <Button size="sm" variant="ghost" loading={withdraw.isPending} onClick={() => withdraw.mutate(offer.id)}>
                  {ruApp.offers.withdraw}
                </Button>
              ) : null}
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}

function ReceivedOffers() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [rejecting, setRejecting] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const offers = useQuery({
    queryKey: ["offers", "received"],
    queryFn: async () => unwrapList(await api<Page<DealRequest> | DealRequest[]>("offers/received/")),
  });

  const accept = useMutation({
    mutationFn: (id: string) => api<{ id: string }>(`offers/${id}/accept/`, { method: "POST", json: {} }),
    onSuccess: (deal) => {
      toast.success(ruApp.offers.accepted);
      queryClient.invalidateQueries({ queryKey: ["offers"] });
      router.push(`/deals/${deal.id}`);
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const reject = useMutation({
    mutationFn: (id: string) => api(`offers/${id}/reject/`, { method: "POST", json: { reason } }),
    onSuccess: () => {
      toast.success(ruApp.offers.rejected);
      setRejecting(null);
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["offers"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (offers.isLoading) return <LoadingState />;
  if (offers.isError) return <ErrorState message={errorText(offers.error)} onRetry={() => offers.refetch()} />;
  const items = offers.data ?? [];
  if (items.length === 0) return <EmptyState title={ruApp.offers.empty} />;

  return (
    <ul className="space-y-3">
      {items.map((offer) => (
        <li key={offer.id} className="space-y-4 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
          <ListingFullCard listing={offer.listing} />
          <div className="flex flex-wrap items-start justify-between gap-4 border-t border-graphite-100 pt-4">
            <div className="space-y-1">
              <p className="font-medium text-graphite-900">
                {ruApp.offers.buyer}: {offer.buyer.full_name || offer.buyer.email}
              </p>
              <p className="text-sm text-graphite-600">
                {ruApp.offers.price}: {formatMoney(offer.proposed_price)}
              </p>
              {offer.message ? <p className="text-sm text-graphite-600">{offer.message}</p> : null}
              <p className="text-xs text-graphite-500">{formatDateTime(offer.created_at)}</p>
            </div>
            <StatusBadge status={offer.status} />
          </div>

          {offer.status === "PENDING_SELLER" ? (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" loading={accept.isPending && accept.variables === offer.id} onClick={() => accept.mutate(offer.id)}>
                {ruApp.offers.accept}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => setRejecting(rejecting === offer.id ? null : offer.id)}>
                {ruApp.offers.reject}
              </Button>
            </div>
          ) : null}

          {rejecting === offer.id ? (
            <div className="space-y-2">
              <Field label={ruApp.offers.rejectReason} htmlFor={`reason-${offer.id}`}>
                <Textarea id={`reason-${offer.id}`} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
              </Field>
              <Button size="sm" variant="danger" loading={reject.isPending} onClick={() => reject.mutate(offer.id)}>
                {ruApp.offers.reject}
              </Button>
            </div>
          ) : null}
        </li>
      ))}
    </ul>
  );
}
