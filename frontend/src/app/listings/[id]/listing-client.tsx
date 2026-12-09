"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { formatArea, formatDate, formatMoney } from "@/lib/format";
import { mediaUrl } from "@/lib/media";
import { useMe } from "@/lib/use-me";
import { ListingDetail } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";

const offerSchema = z.object({
  proposed_price: z
    .string()
    .min(1, ruApp.listings.offerPriceRequired)
    .refine((v) => Number(v.replace(/\s/g, "")) > 0, ruApp.listings.offerPriceInvalid),
  message: z.string().max(1000, ruApp.listings.offerMessageTooLong).optional(),
});
type OfferValues = z.infer<typeof offerSchema>;

export function ListingClient({ id }: { id: string }) {
  const listing = useQuery({ queryKey: ["listing", id], queryFn: () => api<ListingDetail>(`listings/${id}/`) });

  if (listing.isLoading) return <LoadingState />;
  if (listing.isError) {
    return (listing.error as ApiError).status === 404 ? (
      <EmptyState title={ruApp.common.notFoundTitle} description={ruApp.common.notFoundText} />
    ) : (
      <ErrorState message={listing.error.message} onRetry={() => listing.refetch()} />
    );
  }
  const data = listing.data!;
  const p = data.property;

  return (
    <article className="grid gap-10 lg:grid-cols-[1fr_360px]">
      <div className="space-y-8">
        <Gallery photos={data.photos} alt={p.address} />
        <header className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={data.verification_status} />
            {data.status !== "ACTIVE" ? <StatusBadge status={data.status} /> : null}
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{p.address}</h1>
          <p className="text-sm text-graphite-600">
            {p.district}, {p.city}
          </p>
          {data.verification_status !== "VERIFIED" ? (
            <p className="rounded-lg bg-graphite-100 px-3 py-2 text-xs text-graphite-600">{ru.listing.notVerifiedNote}</p>
          ) : null}
        </header>

        <dl className="grid grid-cols-2 gap-6 rounded-xl border border-graphite-200 bg-white p-6 shadow-card sm:grid-cols-3">
          <Spec label={ru.listing.rooms} value={String(p.rooms)} />
          <Spec label={ru.listing.area} value={formatArea(p.total_area)} />
          <Spec label={ruApp.listings.livingShort} value={p.living_area ? formatArea(p.living_area) : "—"} />
          <Spec label={ruApp.listings.kitchenShort} value={p.kitchen_area ? formatArea(p.kitchen_area) : "—"} />
          <Spec label={ru.listing.floor} value={`${p.floor} ${ruApp.listings.floorOf} ${p.total_floors}`} />
          <Spec label={ruApp.listings.buildingYearShort} value={p.building_year ? String(p.building_year) : "—"} />
        </dl>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-graphite-900">{ru.listing.description}</h2>
          <p className="whitespace-pre-line text-sm leading-relaxed text-graphite-700">{data.description}</p>
          <p className="text-xs text-graphite-400">
            {ruApp.listings.publishedOn} {formatDate(data.published_at)}
          </p>
        </section>
      </div>

      <aside className="h-fit space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card lg:sticky lg:top-8">
        <p className="text-2xl font-semibold text-graphite-900">{formatMoney(data.price, data.currency)}</p>
        <OfferPanel listingId={id} isOwner={data.is_owner} />
      </aside>
    </article>
  );
}

function Spec({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-graphite-400">{label}</dt>
      <dd className="text-sm font-medium text-graphite-900">{value}</dd>
    </div>
  );
}

function Gallery({ photos, alt }: { photos: { id: string; url: string }[]; alt: string }) {
  const [active, setActive] = useState(0);
  if (photos.length === 0) {
    return (
      <div className="flex aspect-[16/10] items-center justify-center rounded-xl bg-graphite-100 text-sm text-graphite-400">
        {ruApp.listings.noPhotosLabel}
      </div>
    );
  }
  return (
    <div className="space-y-3">
      {/* eslint-disable-next-line @next/next/no-img-element -- signed, short-lived backend URL */}
      <img
        src={mediaUrl(photos[active].url) ?? undefined}
        alt={`${alt}, ${ruApp.listings.galleryPhoto} ${active + 1}`}
        className="aspect-[16/10] w-full rounded-xl object-cover"
      />
      {photos.length > 1 ? (
        <div className="flex gap-2 overflow-x-auto">
          {photos.map((photo, index) => (
            <button
              key={photo.id}
              type="button"
              onClick={() => setActive(index)}
              aria-label={`${ruApp.listings.galleryPhoto} ${index + 1}`}
              aria-pressed={index === active}
              className={`h-16 w-24 shrink-0 overflow-hidden rounded-lg border ${
                index === active ? "border-brand-600" : "border-graphite-200"
              }`}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={mediaUrl(photo.url) ?? undefined} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function OfferPanel({ listingId, isOwner }: { listingId: string; isOwner: boolean }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const me = useMe();
  const form = useForm<OfferValues>({
    resolver: zodResolver(offerSchema),
    defaultValues: { proposed_price: "", message: "" },
  });

  const submit = useMutation({
    mutationFn: (values: OfferValues) =>
      api(`listings/${listingId}/offers/`, {
        method: "POST",
        json: { proposed_price: values.proposed_price.replace(/\s/g, ""), message: values.message ?? "" },
      }),
    onSuccess: () => {
      toast.success(ru.listing.offerSent);
      form.reset();
      queryClient.invalidateQueries({ queryKey: ["offers"] });
    },
    onError: (error: Error) => toast.error(error.message),
  });

  if (me.isLoading) return <LoadingState label="" />;
  if (!me.data) {
    return (
      <div className="space-y-3">
        <p className="text-sm text-graphite-600">{ru.listing.loginToOffer}</p>
        <Link href="/login" className="block">
          <Button className="w-full">{ru.nav.login}</Button>
        </Link>
      </div>
    );
  }
  if (isOwner) return <p className="text-sm text-graphite-600">{ruApp.listings.ownListing}</p>;
  if (!me.data.roles.includes("BUYER")) return <p className="text-sm text-graphite-600">{ruApp.listings.onlyBuyersOffer}</p>;

  const { register, handleSubmit, formState } = form;
  return (
    <form onSubmit={handleSubmit((values) => submit.mutate(values))} className="space-y-4" noValidate>
      <Field label={ru.listing.offerPrice} htmlFor="proposed_price" error={formState.errors.proposed_price?.message} hint={ruApp.listings.offerHint}>
        <Input id="proposed_price" inputMode="numeric" invalid={!!formState.errors.proposed_price} {...register("proposed_price")} />
      </Field>
      <Field label={ru.listing.offerMessage} htmlFor="message" error={formState.errors.message?.message}>
        <Textarea id="message" invalid={!!formState.errors.message} {...register("message")} />
      </Field>
      <Button type="submit" className="w-full" loading={submit.isPending}>
        {ru.listing.submitOffer}
      </Button>
    </form>
  );
}
