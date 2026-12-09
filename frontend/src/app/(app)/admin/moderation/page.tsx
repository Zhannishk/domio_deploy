"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { formatDateTime } from "@/lib/format";
import { ListingDetail, ListingHistoryEntry, Page, unwrapList } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { ListingFullCard } from "@/components/listings/listing-full-card";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

function fieldLabel(field: string) {
  return ruApp.moderation.fields[field] ?? field;
}

/** Edits to the listing, newest first, with the old and new values of each changed field. Open by default. */
function ChangesPanel({ listingId }: { listingId: string }) {
  const history = useQuery({
    queryKey: ["moderation-history", listingId],
    queryFn: async () => (await api<{ results: ListingHistoryEntry[] }>(`admin-api/moderation/listings/${listingId}/history/`)).results,
  });

  if (history.isLoading) return <p className="text-sm text-graphite-600">{ruApp.moderation.historyLoading}</p>;
  if (history.isError) return <ErrorState message={errorText(history.error)} onRetry={() => history.refetch()} />;

  const entries = [...(history.data ?? [])].reverse();
  if (entries.length === 0) return <p className="text-sm text-graphite-600">{ruApp.moderation.historyEmpty}</p>;

  return (
    <div className="space-y-3">
      <h3 className="text-sm font-semibold text-graphite-900">{ruApp.moderation.history}</h3>
      <ol className="space-y-3 border-l-2 border-brand-200 pl-4">
        {entries.map((entry, index) => (
          <li key={index} className="space-y-1 text-sm">
            <p className="font-medium text-graphite-900">
              {ruApp.moderation.actions[entry.action] ?? entry.action}
              <span className="ml-2 font-normal text-graphite-500">
                {entry.actor_name || "—"} · {formatDateTime(entry.created_at)}
              </span>
            </p>
            {Object.entries(entry.changes).map(([field, change]) => (
              <p key={field} className="rounded bg-amber-50 px-2 py-1 text-graphite-800">
                <span className="font-medium">{fieldLabel(field)}:</span> {ruApp.moderation.historyFrom} «{change.old}» →{" "}
                {ruApp.moderation.historyTo} «{change.new}»
              </p>
            ))}
            {entry.filename ? <p className="text-graphite-700">{entry.filename}</p> : null}
            {entry.comment ? <p className="text-graphite-700">{entry.comment}</p> : null}
          </li>
        ))}
      </ol>
    </div>
  );
}

export default function ModerationPage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [comments, setComments] = useState<Record<string, string>>({});
  const [rejectError, setRejectError] = useState<Record<string, string>>({});

  const queue = useQuery({
    queryKey: ["moderation"],
    queryFn: async () => unwrapList(await api<Page<ListingDetail> | ListingDetail[]>("admin-api/moderation/listings/")),
  });

  const decide = useMutation({
    mutationFn: ({ id, action, comment }: { id: string; action: "approve" | "reject"; comment: string }) =>
      api(`admin-api/moderation/listings/${id}/${action}/`, { method: "POST", json: { comment } }),
    onSuccess: () => {
      toast.success(ruApp.moderation.done);
      queryClient.invalidateQueries({ queryKey: ["moderation"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (queue.isLoading) return <LoadingState />;
  if (queue.isError) return <ErrorState message={errorText(queue.error)} onRetry={() => queue.refetch()} />;
  const items = queue.data ?? [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.moderation.title}</h1>
      {items.length === 0 ? <EmptyState title={ruApp.moderation.empty} /> : null}
      <ul className="space-y-6">
        {items.map((l) => {
          const comment = comments[l.id] ?? "";
          return (
            <li key={l.id} className="space-y-5 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm text-graphite-600">{ruApp.moderation.card.id}: {l.id.slice(0, 8)}</p>
                <StatusBadge status={l.status} />
              </div>
              <ListingFullCard listing={l} />
              <div className="space-y-3 border-t border-graphite-100 pt-4">
                <ChangesPanel listingId={l.id} />
              </div>
              <Field label={ruApp.moderation.comment} htmlFor={`c-${l.id}`} error={rejectError[l.id]}>
                <Textarea
                  id={`c-${l.id}`}
                  rows={2}
                  value={comment}
                  onChange={(e) => setComments({ ...comments, [l.id]: e.target.value })}
                  invalid={!!rejectError[l.id]}
                />
              </Field>
              <div className="flex gap-2">
                <Button size="sm" loading={decide.isPending} onClick={() => decide.mutate({ id: l.id, action: "approve", comment })}>
                  {ruApp.moderation.approve}
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => {
                    if (!comment.trim()) {
                      setRejectError({ ...rejectError, [l.id]: ruApp.moderation.rejectCommentRequired });
                      return;
                    }
                    setRejectError({ ...rejectError, [l.id]: "" });
                    decide.mutate({ id: l.id, action: "reject", comment: comment.trim() });
                  }}
                >
                  {ruApp.moderation.reject}
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
