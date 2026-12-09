"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { mediaUrl } from "@/lib/media";
import { ListingDetail } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";
import { EditListingForm } from "../../listing-form";
import { useState } from "react";

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

export function EditListingClient({ id }: { id: string }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const listing = useQuery({
    queryKey: ["listing-edit", id],
    queryFn: () => api<ListingDetail>(`listings/${id}/`),
  });

  const submit = useMutation({
    mutationFn: () => api(`listings/${id}/submit/`, { method: "POST", json: {} }),
    onSuccess: () => {
      toast.success(ruApp.listings.submitted);
      queryClient.invalidateQueries({ queryKey: ["listing-edit", id] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const archive = useMutation({
    mutationFn: () => api(`listings/${id}/archive/`, { method: "POST", json: {} }),
    onSuccess: () => {
      toast.success(ruApp.listings.archived);
      queryClient.invalidateQueries({ queryKey: ["listing-edit", id] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (listing.isLoading) return <LoadingState />;
  if (listing.isError) {
    return (listing.error as ApiError).status === 404 ? (
      <EmptyState title={ruApp.listings.notFound} />
    ) : (
      <ErrorState message={errorText(listing.error)} onRetry={() => listing.refetch()} />
    );
  }
  const l = listing.data!;
  const canSubmit = l.photos.length > 0 && l.description.trim().length > 0 && ["DRAFT", "REJECTED"].includes(l.status);
  const canArchive = !["SOLD", "ARCHIVED", "UNDER_DEAL"].includes(l.status);

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_320px]">
      <div className="space-y-6">
        <div className="space-y-2">
          <Link href="/listings/mine" className="text-sm text-graphite-500 hover:text-graphite-800">← {ruApp.listings.mineTitle}</Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.listings.editTitle}</h1>
            <StatusBadge status={l.status} />
          </div>
          <p className="text-sm text-graphite-600">
            {l.property.address}, {l.property.district}, {l.property.city}
          </p>
          {l.moderation_comment ? (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{l.moderation_comment}</p>
          ) : null}
        </div>
        <EditListingForm listing={l} />
      </div>

      <aside className="h-fit space-y-6 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
        <PhotosPanel listingId={id} photos={l.photos} />
        <VerificationPanel listing={l} />
        <div className="space-y-3 border-t border-graphite-200 pt-6">
          <Button className="w-full" disabled={!canSubmit} loading={submit.isPending} onClick={() => submit.mutate()}>
            {ruApp.listings.submit}
          </Button>
          {canArchive ? (
            <Button variant="secondary" className="w-full" loading={archive.isPending} onClick={() => archive.mutate()}>
              {ruApp.listings.archive}
            </Button>
          ) : null}
        </div>
      </aside>
    </div>
  );
}

function PhotosPanel({ listingId, photos }: { listingId: string; photos: { id: string; url: string }[] }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [files, setFiles] = useState<File[]>([]);

  const upload = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      files.forEach((file) => fd.append("files", file));
      return api(`listings/${listingId}/photos/`, { method: "POST", form: fd });
    },
    onSuccess: () => {
      toast.success(files.length > 1 ? ruApp.listings.photosUploaded : ruApp.listings.photoUploaded);
      setFiles([]);
      queryClient.invalidateQueries({ queryKey: ["listing-edit", listingId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const remove = useMutation({
    mutationFn: (photoId: string) => api(`listings/${listingId}/photos/${photoId}/`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["listing-edit", listingId] }),
    onError: (error) => toast.error(errorText(error)),
  });

  return (
    <section className="space-y-4">
      <h2 className="text-sm font-semibold text-graphite-900">{ruApp.listings.photosTitle}</h2>
      {photos.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.listings.noPhotos}</p> : null}
      <ul className="grid grid-cols-3 gap-2">
        {photos.map((p) => (
          <li key={p.id} className="relative">
            {/* eslint-disable-next-line @next/next/no-img-element -- signed, short-lived backend URL */}
            <img src={mediaUrl(p.url) ?? undefined} alt="" className="aspect-square w-full rounded-lg object-cover" />
            <button
              type="button"
              onClick={() => remove.mutate(p.id)}
              aria-label={ruApp.listings.removePhoto}
              className="absolute right-1 top-1 rounded bg-white/90 px-1.5 text-xs text-graphite-700"
            >
              ×
            </button>
          </li>
        ))}
      </ul>
      <Field label={ruApp.listings.photoUpload} htmlFor="photo-file" hint={ruApp.listings.photoHint}>
        <input
          id="photo-file"
          type="file"
          multiple
          accept="image/jpeg,image/png,image/webp"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
          className="block w-full text-sm text-graphite-600 file:mr-3 file:rounded-lg file:border-0 file:bg-graphite-100 file:px-3 file:py-2 file:text-sm"
        />
      </Field>
      <Button variant="secondary" size="sm" disabled={files.length === 0} loading={upload.isPending} onClick={() => upload.mutate()}>
        {files.length > 1 ? ruApp.listings.uploadPhotos : ruApp.listings.photoUpload}
        {files.length > 0 ? ` (${files.length})` : ""}
      </Button>
    </section>
  );
}

/** The seller or realtor proves their authority over the property. A DOMIO administrator reviews the document. */
function VerificationPanel({ listing }: { listing: ListingDetail }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const isOwner = listing.publisher_type === "OWNER";
  const propertyId = listing.property.id;

  const claim = useMutation({
    mutationFn: async () => {
      const fd = new FormData();
      fd.append("file", file as File);
      fd.append("title", (file as File).name);
      const uploaded = await api<{ document_id: string }>(`properties/${propertyId}/documents/`, { method: "POST", form: fd });
      if (isOwner) {
        return api(`properties/${propertyId}/ownership-claims/`, { method: "POST", json: { evidence_id: uploaded.document_id, share: 100 } });
      }
      return api(`properties/${propertyId}/representation-claims/`, { method: "POST", json: { mandate_document_id: uploaded.document_id } });
    },
    onSuccess: () => {
      toast.success(ruApp.verification.sent);
      setFile(null);
      queryClient.invalidateQueries({ queryKey: ["listing-edit", listing.id] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  return (
    <section className="space-y-3 border-t border-graphite-200 pt-6">
      <h2 className="text-sm font-semibold text-graphite-900">{ruApp.verification.title}</h2>
      <div className="flex items-center gap-2">
        <StatusBadge status={listing.verification_status} />
      </div>
      <p className="text-sm text-graphite-600">{isOwner ? ruApp.verification.ownerHint : ruApp.verification.representativeHint}</p>
      {listing.verification_status === "PENDING" ? (
        <p className="text-sm text-graphite-600">{ruApp.verification.pendingNote}</p>
      ) : null}
      {listing.verification_status !== "VERIFIED" ? (
        <>
          <Field label={ruApp.verification.fileLabel} htmlFor="verification-file">
            <input
              id="verification-file"
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-graphite-600 file:mr-3 file:rounded-lg file:border-0 file:bg-graphite-100 file:px-3 file:py-2 file:text-sm"
            />
          </Field>
          <Button variant="secondary" size="sm" disabled={!file} loading={claim.isPending} onClick={() => claim.mutate()}>
            {ruApp.verification.submit}
          </Button>
        </>
      ) : null}
    </section>
  );
}
