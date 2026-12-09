import { ru } from "@/i18n/ru";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "brand" | "warning" | "danger";

const TONE_BY_STATUS: Record<string, Tone> = {
  ACTIVE: "brand",
  VERIFIED: "brand",
  COMPLETED: "brand",
  ACCEPTED: "brand",
  PENDING_MODERATION: "warning",
  PENDING: "warning",
  PENDING_SELLER: "warning",
  PENDING_APPROVAL: "warning",
  SENT: "warning",
  UNDER_DEAL: "warning",
  DISPUTED: "danger",
  REJECTED: "danger",
  CANCELLED: "danger",
  SUSPENDED: "danger",
  UNVERIFIED: "neutral",
};

const TONE_CLASSES: Record<Tone, string> = {
  neutral: "bg-graphite-100 text-graphite-600 ring-graphite-200",
  brand: "bg-brand-50 text-brand-700 ring-brand-100",
  warning: "bg-amber-50 text-amber-800 ring-amber-200",
  danger: "bg-red-50 text-red-700 ring-red-200",
};

/**
 * Status indicator. An unverified listing is always shown with the neutral "Не подтверждено" label,
 * never with the verified styling.
 */
export function StatusBadge({ status }: { status: string }) {
  const label = (ru.status as Record<string, string>)[status] ?? status;
  const tone = TONE_BY_STATUS[status] ?? "neutral";
  return (
    <span className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset", TONE_CLASSES[tone])}>
      {label}
    </span>
  );
}
