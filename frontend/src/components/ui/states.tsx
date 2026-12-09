import { ReactNode } from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import { ru } from "@/i18n/ru";
import { Button } from "./button";

export function LoadingState({ label = ru.common.loading }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-12 text-sm text-graphite-400">
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
      {label}
    </div>
  );
}

export function EmptyState({ title = ru.common.emptyTitle, description, action }: { title?: string; description?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-graphite-200 bg-white px-6 py-12 text-center">
      <Inbox className="h-8 w-8 text-graphite-400" aria-hidden />
      <p className="font-medium text-graphite-800">{title}</p>
      {description ? <p className="max-w-md text-sm text-graphite-400">{description}</p> : null}
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-xl border border-red-200 bg-red-50 px-6 py-8 text-center">
      <AlertTriangle className="h-6 w-6 text-red-600" aria-hidden />
      <p className="font-medium text-red-800">{ru.common.errorTitle}</p>
      <p className="text-sm text-red-700">{message}</p>
      {onRetry ? (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          {ru.common.retry}
        </Button>
      ) : null}
    </div>
  );
}
