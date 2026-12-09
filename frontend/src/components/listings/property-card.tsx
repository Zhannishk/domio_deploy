import Link from "next/link";
import { BedDouble, Building2, Layers } from "lucide-react";
import { mediaUrl } from "@/lib/media";
import { formatArea, formatMoney } from "@/lib/format";
import { StatusBadge } from "@/components/ui/status-badge";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";

export type ListingSummary = {
  id: string;
  price: string;
  currency: string;
  status: string;
  verification_status: string;
  publisher_type: string;
  published_at: string | null;
  cover_photo: string | null;
  property: {
    address: string;
    district: string;
    city: string;
    rooms: number;
    total_area: string;
    floor: number;
    total_floors: number;
  };
};

export function PropertyCard({ listing }: { listing: ListingSummary }) {
  const p = listing.property;
  return (
    <Link
      href={`/listings/${listing.id}`}
      className="group flex flex-col overflow-hidden rounded-xl border border-graphite-200 bg-white shadow-card transition-colors hover:border-graphite-400"
    >
      <div className="relative aspect-[4/3] bg-graphite-100">
        {listing.cover_photo ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed, short-lived backend URL
          <img src={mediaUrl(listing.cover_photo) ?? undefined} alt={p.address} className="h-full w-full object-cover" loading="lazy" />
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-graphite-400">{ruApp.shared.noPhoto}</div>
        )}
        {listing.verification_status === "VERIFIED" ? (
          <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-xs font-medium text-brand-700 shadow-card">
            {ruApp.shared.verifiedBadge}
          </span>
        ) : null}
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div>
          <p className="text-lg font-semibold text-graphite-900">{formatMoney(listing.price, listing.currency)}</p>
          <p className="truncate text-sm text-graphite-600">{p.address}</p>
          <p className="text-xs text-graphite-400">{p.district}</p>
        </div>
        <dl className="mt-auto grid grid-cols-3 gap-2 text-xs text-graphite-600">
          <div className="flex items-center gap-1.5"><BedDouble className="h-3.5 w-3.5" aria-hidden /> {p.rooms} {ru.listing.rooms}</div>
          <div className="flex items-center gap-1.5"><Layers className="h-3.5 w-3.5" aria-hidden /> {formatArea(p.total_area)}</div>
          <div className="flex items-center gap-1.5"><Building2 className="h-3.5 w-3.5" aria-hidden /> {p.floor}/{p.total_floors}</div>
        </dl>
        <div className="flex items-center justify-between">
          <StatusBadge status={listing.verification_status} />
          {listing.status !== "ACTIVE" ? <StatusBadge status={listing.status} /> : null}
        </div>
      </div>
    </Link>
  );
}
