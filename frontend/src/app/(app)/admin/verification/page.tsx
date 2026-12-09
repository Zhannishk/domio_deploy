"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { mediaUrl } from "@/lib/media";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";

type ClaimRow = {
  id: string;
  address: string;
  district: string;
  status: string;
  document_id: string | null;
  document_title: string;
  version_id: string | null;
  owner?: string;
  owner_name?: string;
  representative?: string;
  representative_name?: string;
};

type Queue = { ownership: ClaimRow[]; representation: ClaimRow[] };

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

function ClaimCard({ claim, kind }: { claim: ClaimRow; kind: "ownership" | "representation" }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState<string | null>(null);

  // The tab opens synchronously on click (so browsers do not block it), then points at the signed link.
  const openDocument = useMutation({
    mutationFn: async (tab: Window | null) => {
      const { url } = await api<{ url: string }>(
        `documents/${claim.document_id}/versions/${claim.version_id}/download-link/`,
        { method: "POST", json: {} },
      );
      if (tab) tab.location.href = mediaUrl(url) ?? "about:blank";
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const decide = useMutation({
    mutationFn: (decision: "VERIFIED" | "REJECTED") =>
      api(`admin-api/verification/${kind}/${claim.id}/decision/`, { method: "POST", json: { decision, comment: comment.trim() } }),
    onSuccess: () => {
      toast.success(ruApp.verification.done);
      setComment("");
      queryClient.invalidateQueries({ queryKey: ["verification-queue"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const person = kind === "ownership" ? claim.owner_name || claim.owner : claim.representative_name || claim.representative;

  return (
    <li className="space-y-4 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-medium text-graphite-900">{claim.address}</p>
          <p className="text-sm text-graphite-600">{claim.district}</p>
          <p className="text-sm text-graphite-600">
            {kind === "ownership" ? ruApp.verification.owner : ruApp.verification.representative}: {person}
          </p>
        </div>
        <StatusBadge status={claim.status} />
      </div>

      {claim.document_id && claim.version_id ? (
        <Button variant="secondary" size="sm" loading={openDocument.isPending} onClick={() => openDocument.mutate(window.open("about:blank", "_blank"))}>
          {ruApp.verification.openDocument}: {claim.document_title}
        </Button>
      ) : (
        <p className="text-sm text-graphite-600">{ruApp.verification.noDocument}</p>
      )}

      <Field label={ruApp.verification.comment} htmlFor={`vc-${claim.id}`} error={commentError ?? undefined}>
        <Textarea id={`vc-${claim.id}`} rows={2} value={comment} onChange={(e) => setComment(e.target.value)} invalid={!!commentError} />
      </Field>
      <div className="flex gap-2">
        <Button size="sm" disabled={!claim.document_id} loading={decide.isPending} onClick={() => decide.mutate("VERIFIED")}>
          {ruApp.verification.approve}
        </Button>
        <Button
          size="sm"
          variant="danger"
          onClick={() => {
            if (!comment.trim()) {
              setCommentError(ruApp.verification.rejectCommentRequired);
              return;
            }
            setCommentError(null);
            decide.mutate("REJECTED");
          }}
        >
          {ruApp.verification.reject}
        </Button>
      </div>
    </li>
  );
}

export default function VerificationPage() {
  const queue = useQuery({
    queryKey: ["verification-queue"],
    queryFn: () => api<Queue>("admin-api/verification/queue/"),
  });

  if (queue.isLoading) return <LoadingState />;
  if (queue.isError) return <ErrorState message={errorText(queue.error)} onRetry={() => queue.refetch()} />;

  const ownership = queue.data?.ownership ?? [];
  const representation = queue.data?.representation ?? [];
  const empty = ownership.length === 0 && representation.length === 0;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.verification.queueTitle}</h1>
      {empty ? <EmptyState title={ruApp.verification.queueEmpty} /> : null}
      {ownership.length > 0 ? (
        <ul className="space-y-4">
          {ownership.map((claim) => <ClaimCard key={claim.id} claim={claim} kind="ownership" />)}
        </ul>
      ) : null}
      {representation.length > 0 ? (
        <ul className="space-y-4">
          {representation.map((claim) => <ClaimCard key={claim.id} claim={claim} kind="representation" />)}
        </ul>
      ) : null}
    </div>
  );
}
