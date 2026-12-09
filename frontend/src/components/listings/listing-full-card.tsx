import { ruApp } from "@/i18n/ru-app";
import { formatArea, formatMoney } from "@/lib/format";
import { mediaUrl } from "@/lib/media";
import { ListingDetail } from "@/lib/types";

/** Full listing card: photos, property facts, price, contacts and description. Used by moderators and in offers. */
export function ListingFullCard({ listing }: { listing: ListingDetail }) {
  const p = listing.property;
  const facts: [string, string][] = [
    [ruApp.moderation.card.district, p.district],
    [ruApp.moderation.card.rooms, String(p.rooms)],
    [ruApp.moderation.card.area, formatArea(p.total_area)],
    [ruApp.moderation.card.floor, `${p.floor} / ${p.total_floors}`],
    [ruApp.moderation.card.year, p.building_year ? String(p.building_year) : "—"],
    [ruApp.listings.buildingType, ruApp.listings.buildingTypes[p.building_type] ?? p.building_type],
    [ruApp.listings.condition, ruApp.listings.conditions[p.condition] ?? p.condition],
    [ruApp.moderation.card.publisher, ruApp.listings.fields[listing.publisher_type] ?? listing.publisher_type],
    [ruApp.moderation.card.contact, `${listing.contact_person}, ${listing.contact_phone}`],
  ];

  return (
    <div className="grid gap-5 md:grid-cols-[1fr_1.2fr]">
      <div>
        {listing.photos.length === 0 ? (
          <p className="rounded-lg bg-graphite-100 px-3 py-10 text-center text-sm text-graphite-600">{ruApp.moderation.card.noPhotos}</p>
        ) : (
          <ul className="grid grid-cols-2 gap-2">
            {listing.photos.map((photo) => (
              <li key={photo.id}>
                {/* eslint-disable-next-line @next/next/no-img-element -- signed, short-lived backend URL */}
                <img src={mediaUrl(photo.url) ?? undefined} alt="" className="aspect-[4/3] w-full rounded-lg object-cover" />
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="space-y-4">
        <div>
          <p className="text-lg font-semibold text-graphite-900">{p.address}</p>
          <p className="text-sm text-graphite-600">{p.city}, {p.district}</p>
          <p className="mt-2 text-xl font-semibold text-brand-700">{formatMoney(listing.price, listing.currency)}</p>
        </div>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
          {facts.map(([label, value]) => (
            <div key={label}>
              <dt className="text-graphite-500">{label}</dt>
              <dd className="font-medium text-graphite-900">{value}</dd>
            </div>
          ))}
        </dl>
        <div>
          <p className="text-sm font-medium text-graphite-800">{ruApp.moderation.card.description}</p>
          <p className="whitespace-pre-line text-sm text-graphite-700">{listing.description || "—"}</p>
        </div>
      </div>
    </div>
  );
}
