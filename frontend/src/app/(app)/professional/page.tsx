"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { formatDate } from "@/lib/format";
import { Assignment, Invitation, OwnProfessionalProfile, Page, unwrapList } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";

const schema = z.object({
  category: z.enum(["LAWYER", "APPRAISER", "NOTARY"]),
  display_name: z.string().trim().min(2, ruApp.shared.displayNameRequired).max(150),
  specializations: z.string().max(300).optional(),
  description: z.string().max(3000).optional(),
  experience_years: z.string().optional(),
  city: z.string().trim().min(2).max(80),
  contact_phone: z.string().max(20).optional(),
  contact_email: z.string().email().or(z.literal("")).optional(),
});
type ProfileValues = z.infer<typeof schema>;

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

export default function ProfessionalPage() {
  const toast = useToast();
  const queryClient = useQueryClient();

  const profile = useQuery({
    queryKey: ["professional-me"],
    queryFn: () => api<OwnProfessionalProfile | { detail: null }>("professionals/me/"),
  });

  const form = useForm<ProfileValues>({
    resolver: zodResolver(schema),
    defaultValues: { category: "LAWYER", display_name: "", city: "Алматы" },
  });

  useEffect(() => {
    const data = profile.data;
    if (data && "id" in data) {
      form.reset({
        category: data.category as ProfileValues["category"],
        display_name: data.display_name,
        specializations: data.specializations,
        description: data.description,
        experience_years: data.experience_years == null ? "" : String(data.experience_years),
        city: data.city,
        contact_phone: data.contact_phone,
        contact_email: data.contact_email,
      });
    }
  }, [profile.data, form]);

  const save = useMutation({
    mutationFn: (v: ProfileValues) =>
      api("professionals/me/", {
        method: "PUT",
        json: {
          ...v,
          experience_years: v.experience_years ? Number(v.experience_years) : null,
        },
      }),
    onSuccess: () => {
      toast.success(ruApp.professional.saved);
      queryClient.invalidateQueries({ queryKey: ["professional-me"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (profile.isLoading) return <LoadingState />;
  if (profile.isError) return <ErrorState message={errorText(profile.error)} onRetry={() => profile.refetch()} />;

  const current = profile.data && "id" in profile.data ? profile.data : null;
  const e = form.formState.errors;

  return (
    <div className="space-y-10">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.professional.title}</h1>

      <section className="space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-base font-semibold text-graphite-900">{ruApp.professional.profileTitle}</h2>
          {current ? <StatusBadge status={current.status} /> : null}
        </div>
        {current?.status_reason ? <p className="text-sm text-red-700">{current.status_reason}</p> : null}
        {!current ? <p className="text-sm text-graphite-600">{ruApp.professional.noProfile}</p> : null}
        <p className="text-sm text-graphite-600">{ruApp.professional.statusNotice}</p>

        <form onSubmit={form.handleSubmit((v) => save.mutate(v))} noValidate className="grid gap-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card sm:grid-cols-2">
          <Field label={ruApp.professional.categoryLabel} htmlFor="p-category">
            <Select id="p-category" {...form.register("category")}>
              {Object.entries(ruApp.professional.categories).map(([code, label]) => (
                <option key={code} value={code}>{label}</option>
              ))}
            </Select>
          </Field>
          <Field label={ruApp.professional.displayName} htmlFor="p-name" error={e.display_name?.message}>
            <Input id="p-name" invalid={!!e.display_name} {...form.register("display_name")} />
          </Field>
          <Field label={ruApp.professional.specializations} htmlFor="p-spec" error={e.specializations?.message}>
            <Input id="p-spec" {...form.register("specializations")} />
          </Field>
          <Field label={ruApp.professional.experience} htmlFor="p-exp" error={e.experience_years?.message}>
            <Input id="p-exp" inputMode="numeric" {...form.register("experience_years")} />
          </Field>
          <Field label={ruApp.professional.city} htmlFor="p-city" error={e.city?.message}>
            <Input id="p-city" invalid={!!e.city} {...form.register("city")} />
          </Field>
          <Field label={ruApp.professional.phone} htmlFor="p-phone" error={e.contact_phone?.message}>
            <Input id="p-phone" {...form.register("contact_phone")} />
          </Field>
          <Field label={ruApp.professional.email} htmlFor="p-email" error={e.contact_email?.message}>
            <Input id="p-email" type="email" {...form.register("contact_email")} />
          </Field>
          <Field label={ruApp.professional.description} htmlFor="p-desc" error={e.description?.message}>
            <Textarea id="p-desc" rows={4} {...form.register("description")} />
          </Field>
          <div className="sm:col-span-2">
            <Button type="submit" loading={save.isPending}>{ruApp.professional.save}</Button>
          </div>
        </form>
      </section>

      <QualificationSection profile={current} />

      <InvitationsSection />
      <AssignmentsSection />
    </div>
  );
}

/** Qualification evidence for the application. Stored privately and visible to DOMIO administrators only. */
function QualificationSection({ profile }: { profile: OwnProfessionalProfile | null }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [files, setFiles] = useState<File[]>([]);

  const upload = useMutation({
    mutationFn: async () => {
      for (const file of files) {
        const fd = new FormData();
        fd.append("file", file);
        await api("professionals/me/qualification-documents/", { method: "POST", form: fd });
      }
    },
    onSuccess: () => {
      toast.success(ruApp.professional.documentsUploaded);
      setFiles([]);
      queryClient.invalidateQueries({ queryKey: ["professional-me"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const docs = profile?.qualification_documents ?? [];
  return (
    <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.professional.documentsTitle}</h2>
      <p className="text-sm text-graphite-600">{ruApp.professional.documentsHint}</p>
      {docs.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.professional.documentsNone}</p> : null}
      {docs.length > 0 ? (
        <ul className="list-disc space-y-1 pl-5 text-sm text-graphite-800">
          {docs.map((doc) => <li key={doc.id}>{doc.filename}</li>)}
        </ul>
      ) : null}
      {profile ? (
        <div className="space-y-3">
          <input
            type="file"
            multiple
            accept="application/pdf,image/jpeg,image/png"
            onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
            className="block w-full text-sm text-graphite-600 file:mr-3 file:rounded-lg file:border-0 file:bg-graphite-100 file:px-3 file:py-2 file:text-sm"
          />
          <Button variant="secondary" size="sm" disabled={files.length === 0} loading={upload.isPending} onClick={() => upload.mutate()}>
            {ruApp.professional.uploadDocuments}{files.length > 0 ? ` (${files.length})` : ""}
          </Button>
        </div>
      ) : (
        <p className="text-sm text-graphite-600">{ruApp.professional.fillProfileFirst}</p>
      )}
    </section>
  );
}

function InvitationsSection() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const invitations = useQuery({
    queryKey: ["invitations-mine"],
    queryFn: async () => unwrapList(await api<Page<Invitation> | Invitation[]>("professionals/invitations/mine/")),
  });

  const respond = useMutation({
    mutationFn: ({ id, accept }: { id: string; accept: boolean }) =>
      api(`professionals/invitations/${id}/respond/`, { method: "POST", json: { accept } }),
    onSuccess: () => {
      toast.success(ruApp.professional.responded);
      queryClient.invalidateQueries({ queryKey: ["invitations-mine"] });
      queryClient.invalidateQueries({ queryKey: ["assignments-mine"] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (invitations.isLoading) return <LoadingState />;
  const items = invitations.data ?? [];

  return (
    <section className="space-y-4">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.professional.invitationsTitle}</h2>
      {invitations.isError ? <ErrorState message={errorText(invitations.error)} /> : null}
      {items.length === 0 && !invitations.isError ? <p className="text-sm text-graphite-600">{ruApp.professional.invitationsEmpty}</p> : null}
      <ul className="space-y-3">
        {items.map((inv) => (
          <li key={inv.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <div className="space-y-1">
              <p className="text-sm text-graphite-800">{inv.message || ruApp.professional.invitationDefault}</p>
              <p className="text-xs text-graphite-500">{formatDate(inv.created_at)}</p>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge status={inv.status} />
              {inv.status === "SENT" ? (
                <>
                  <Button size="sm" loading={respond.isPending} onClick={() => respond.mutate({ id: inv.id, accept: true })}>
                    {ruApp.professional.accept}
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => respond.mutate({ id: inv.id, accept: false })}>
                    {ruApp.professional.decline}
                  </Button>
                </>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function AssignmentsSection() {
  const assignments = useQuery({
    queryKey: ["assignments-mine"],
    queryFn: async () => unwrapList(await api<Page<Assignment> | Assignment[]>("professionals/assignments/mine/")),
  });
  if (assignments.isLoading) return <LoadingState />;
  const items = assignments.data ?? [];
  return (
    <section className="space-y-4">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.professional.assignmentsTitle}</h2>
      {items.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.professional.assignmentsEmpty}</p> : null}
      <ul className="space-y-3">
        {items.map((a) => (
          <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <div>
              <p className="font-medium text-graphite-900">{ruApp.professional.assignmentDeal}</p>
              <p className="text-xs text-graphite-500">{formatDate(a.created_at)}</p>
            </div>
            <StatusBadge status={a.status} />
          </li>
        ))}
      </ul>
    </section>
  );
}
