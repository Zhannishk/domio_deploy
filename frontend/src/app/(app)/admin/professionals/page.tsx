"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { mediaUrl } from "@/lib/media";
import { Page, ProfessionalApplication, unwrapList } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

function ApplicationCard({ application }: { application: ProfessionalApplication }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState<string | null>(null);
  const hasDocuments = application.documents.length > 0;

  // The tab opens synchronously on click (so browsers do not block it), then points at the signed link.
  const openDocument = useMutation({
    mutationFn: async ({ id, tab }: { id: string; tab: Window | null }) => {
      const { url } = await api<{ url: string }>(`admin-api/professionals/qualification-documents/${id}/download-link/`, {
        method: "POST",
        json: {},
      });
      if (tab) tab.location.href = mediaUrl(url) ?? "about:blank";
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const review = useMutation({
    mutationFn: (status: "VERIFIED" | "REJECTED") =>
      api(`admin-api/professionals/${application.id}/review/`, { method: "POST", json: { status, reason: reason.trim() } }),
    onSuccess: () => {
      toast.success(ruApp.adminProfessionals.done);
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["admin-professionals"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  return (
    <li className="space-y-4 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="font-medium text-graphite-900">{application.display_name}</p>
          <p className="text-sm text-graphite-600">
            {ruApp.professional.categories[application.category] ?? application.category} · {application.city}
          </p>
          <p className="text-sm text-graphite-600">
            {ruApp.adminProfessionals.applicant}: {application.user_name}, {application.user_email}
          </p>
          {application.contact_phone || application.contact_email ? (
            <p className="text-sm text-graphite-600">{[application.contact_phone, application.contact_email].filter(Boolean).join(", ")}</p>
          ) : null}
        </div>
        <StatusBadge status={application.status} />
      </div>

      {application.specializations ? <p className="text-sm text-graphite-700">{application.specializations}</p> : null}
      {application.description ? <p className="whitespace-pre-line text-sm text-graphite-700">{application.description}</p> : null}

      <div className="space-y-2">
        <p className="text-sm font-medium text-graphite-800">{ruApp.adminProfessionals.documents}</p>
        {hasDocuments ? (
          <ul className="flex flex-wrap gap-2">
            {application.documents.map((doc) => (
              <li key={doc.id}>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={openDocument.isPending && openDocument.variables?.id === doc.id}
                  onClick={() => openDocument.mutate({ id: doc.id, tab: window.open("about:blank", "_blank") })}
                >
                  {ruApp.adminProfessionals.openDocument}: {doc.filename}
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-graphite-600">{ruApp.adminProfessionals.noDocuments}</p>
        )}
      </div>

      <Field label={ruApp.adminProfessionals.reason} htmlFor={`pr-${application.id}`} error={reasonError ?? undefined}>
        <Textarea id={`pr-${application.id}`} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} invalid={!!reasonError} />
      </Field>
      <div className="flex gap-2">
        <Button size="sm" disabled={!hasDocuments} loading={review.isPending} onClick={() => review.mutate("VERIFIED")}>
          {ruApp.adminProfessionals.approve}
        </Button>
        <Button
          size="sm"
          variant="danger"
          onClick={() => {
            if (!reason.trim()) {
              setReasonError(ruApp.adminProfessionals.reasonRequired);
              return;
            }
            setReasonError(null);
            review.mutate("REJECTED");
          }}
        >
          {ruApp.adminProfessionals.reject}
        </Button>
      </div>
    </li>
  );
}

export default function AdminProfessionalsPage() {
  const queue = useQuery({
    queryKey: ["admin-professionals"],
    queryFn: async () => unwrapList(await api<Page<ProfessionalApplication> | ProfessionalApplication[]>("admin-api/professionals/pending/")),
  });

  if (queue.isLoading) return <LoadingState />;
  if (queue.isError) return <ErrorState message={errorText(queue.error)} onRetry={() => queue.refetch()} />;
  const items = queue.data ?? [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.adminProfessionals.title}</h1>
      {items.length === 0 ? <EmptyState title={ruApp.adminProfessionals.empty} /> : null}
      <ul className="space-y-4">
        {items.map((application) => <ApplicationCard key={application.id} application={application} />)}
      </ul>
    </div>
  );
}
