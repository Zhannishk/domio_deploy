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
import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import { useMe } from "@/lib/use-me";
import { mediaUrl } from "@/lib/media";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { StatusBadge } from "@/components/ui/status-badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { useToast } from "@/components/ui/toast";
import {
  Assignment,
  CompletionStatus,
  Deal,
  DealActivity,
  DealComment,
  DealDocument,
  DealPayment,
  DealTask,
  Invitation,
  ListingDetail,
  Page,
  PublicProfessional,
  Terms,
  unwrapList,
} from "@/lib/types";
import { cn } from "@/lib/utils";

type TabKey = keyof typeof ru.deal.tabs;
const TABS = Object.keys(ru.deal.tabs) as TabKey[];

/** Mirrors _ALLOWED_TRANSITIONS in the backend. The server still enforces every transition. */
const NEXT_STATUSES: Record<string, string[]> = {
  TERMS_AGREEMENT: ["DOCUMENT_PREPARATION", "CANCELLED", "DISPUTED"],
  DOCUMENT_PREPARATION: ["PROFESSIONAL_REVIEW", "CANCELLED", "DISPUTED"],
  PROFESSIONAL_REVIEW: ["DOCUMENT_PREPARATION", "PAYMENT_PROCESS", "CANCELLED", "DISPUTED"],
  PAYMENT_PROCESS: ["REGISTRATION", "CANCELLED", "DISPUTED"],
  REGISTRATION: ["CANCELLED", "DISPUTED"],
};

const PAYMENT_METHODS = ["CASH", "MORTGAGE", "COMBINED"] as const;
const TASK_STAGES = Object.keys(ruApp.checklist.stages);

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : ruApp.common.saveFailed;
}

async function send<T>(path: string, method: "POST" | "PATCH", json?: unknown) {
  return api<T>(path, { method, json: json ?? {} });
}

export function DealRoom({ id }: { id: string }) {
  const [tab, setTab] = useState<TabKey>("overview");
  const me = useMe();
  const deal = useQuery({ queryKey: ["deal", id], queryFn: () => api<Deal>(`deals/${id}/`) });

  if (deal.isLoading || me.isLoading) return <LoadingState />;
  if (deal.isError) {
    return (deal.error as ApiError).status === 404 ? (
      <EmptyState title={ruApp.common.notFoundTitle} description={ruApp.common.notFoundText} />
    ) : (
      <ErrorState message={errorText(deal.error)} onRetry={() => deal.refetch()} />
    );
  }
  const d = deal.data!;
  const isBuyer = me.data?.id === d.buyer.id;
  const counterparty = isBuyer ? d.seller : d.buyer;

  return (
    <div className="space-y-6">
      <header className="space-y-3">
        <Link href="/deals" className="text-sm text-graphite-500 hover:text-graphite-800">
          ← {ruApp.deals.back}
        </Link>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ru.deal.room}</h1>
          <StatusBadge status={d.status} />
        </div>
        <p className="text-sm text-graphite-600">
          {ruApp.room.counterparty}: {counterparty.full_name || counterparty.email}
        </p>
        {d.status === "DISPUTED" ? (
          <p role="status" className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
            {ruApp.room.disputeNotice}
          </p>
        ) : null}
      </header>

      <nav aria-label={ru.deal.room} className="flex gap-1 overflow-x-auto border-b border-graphite-200">
        {TABS.map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            aria-current={tab === key ? "page" : undefined}
            className={cn(
              "shrink-0 border-b-2 px-3 py-2 text-sm",
              tab === key
                ? "border-brand-600 font-medium text-brand-700"
                : "border-transparent text-graphite-500 hover:text-graphite-800",
            )}
          >
            {ru.deal.tabs[key]}
          </button>
        ))}
      </nav>

      {tab === "overview" ? <OverviewTab deal={d} /> : null}
      {tab === "participants" ? <ParticipantsTab deal={d} /> : null}
      {tab === "professionals" ? <ProfessionalsTab dealId={id} /> : null}
      {tab === "documents" ? <DocumentsTab dealId={id} /> : null}
      {tab === "verification" ? <VerificationTab deal={d} /> : null}
      {tab === "checklist" ? <ChecklistTab dealId={id} /> : null}
      {tab === "activity" ? <ActivityTab dealId={id} /> : null}
      {tab === "payment" ? <PaymentTab terms={d.current_terms} deal={d} dealId={id} /> : null}
      {tab === "dispute" ? <DisputeTab deal={d} dealId={id} /> : null}
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-graphite-400">{label}</dt>
      <dd className="font-medium text-graphite-900">{value}</dd>
    </div>
  );
}

/* ----------------------------------------------------------------- overview + terms */

function OverviewTab({ deal }: { deal: Deal }) {
  return (
    <div className="space-y-8">
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <CurrentTermsCard terms={deal.current_terms} updatedAt={deal.updated_at} />
        <TransitionCard deal={deal} />
      </div>
      <TermsSection dealId={deal.id} deal={deal} />
    </div>
  );
}

function CurrentTermsCard({ terms, updatedAt }: { terms: Terms | null; updatedAt: string }) {
  return (
    <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.room.currentTerms}</h2>
      {terms ? (
        <dl className="grid grid-cols-2 gap-4 text-sm">
          <Row label={ru.listing.offerPrice} value={formatMoney(terms.price, terms.currency)} />
          <Row label={ruApp.room.termsVersion} value={`v${terms.version_number}`} />
          <Row label={ruApp.room.paymentMethod} value={ruApp.room.paymentMethods[terms.payment_method] ?? terms.payment_method} />
          <Row label={ruApp.room.handover} value={formatDate(terms.handover_date)} />
          <Row label={ruApp.room.vacating} value={formatDate(terms.vacating_date)} />
        </dl>
      ) : (
        <p className="text-sm text-graphite-600">{ruApp.room.noTerms}</p>
      )}
      <p className="text-xs text-graphite-400">
        {ruApp.room.updatedAt}: {formatDateTime(updatedAt)}
      </p>
    </section>
  );
}

function TransitionCard({ deal }: { deal: Deal }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState("");
  const next = NEXT_STATUSES[deal.status] ?? [];

  const transition = useMutation({
    mutationFn: ({ target, reasonText }: { target: string; reasonText: string }) =>
      send<Deal>(`deals/${deal.id}/transition/`, "POST", { status: target, reason: reasonText }),
    onSuccess: (_data, vars) => {
      toast.success(vars.target === "CANCELLED" ? ruApp.room.cancelDone : ruApp.room.transitionDone);
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["deal", deal.id] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  function go(target: string) {
    if (target === "CANCELLED" && !reason.trim()) {
      setReasonError(ruApp.room.cancelReasonRequired);
      return;
    }
    setReasonError("");
    transition.mutate({ target, reasonText: reason.trim() });
  }

  return (
    <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.room.transitionTitle}</h2>
      {deal.is_terminal ? (
        <p className="text-sm text-graphite-600">
          {deal.status === "COMPLETED" ? ru.status.COMPLETED : ru.status.CANCELLED}
        </p>
      ) : next.length === 0 ? (
        <p className="text-sm text-graphite-600">{ruApp.room.noNextStage}</p>
      ) : (
        <>
          <Field label={ru.deal.cancelReason} htmlFor="reason" error={reasonError} hint={ruApp.room.reasonHint}>
            <Textarea id="reason" rows={2} value={reason} onChange={(e) => setReason(e.target.value)} invalid={!!reasonError} />
          </Field>
          <div className="flex flex-col gap-2">
            {next.map((target) => (
              <Button
                key={target}
                variant={target === "CANCELLED" || target === "DISPUTED" ? "danger" : "secondary"}
                className="w-full justify-start"
                loading={transition.isPending && transition.variables?.target === target}
                onClick={() => go(target)}
              >
                {ru.status[target as keyof typeof ru.status]}
              </Button>
            ))}
          </div>
        </>
      )}
      {deal.cancel_reason ? (
        <p className="text-sm text-graphite-600">
          {ruApp.room.cancelReasonLabel}: {deal.cancel_reason}
        </p>
      ) : null}
    </section>
  );
}

const proposalSchema = z.object({
  price: z
    .string()
    .min(1, ruApp.room.priceRequired)
    .refine((v) => Number(v.replace(/\s/g, "")) > 0, ruApp.room.priceInvalid),
  currency: z.enum(["KZT", "USD"]),
  payment_method: z.enum(PAYMENT_METHODS),
  payment_conditions: z.string().max(2000).optional(),
  deposit_conditions: z.string().max(2000).optional(),
  mortgage_details: z.string().max(2000).optional(),
  handover_date: z.string().optional(),
  vacating_date: z.string().optional(),
  included_items: z.string().max(2000).optional(),
  additional_conditions: z.string().max(2000).optional(),
});
type ProposalValues = z.infer<typeof proposalSchema>;

function TermsSection({ dealId, deal }: { dealId: string; deal: Deal }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const me = useMe();
  // Only the buyer and the seller write and approve terms. Professionals can read them.
  const isParty = !!me.data && (me.data.id === deal.buyer.id || me.data.id === deal.seller.id);
  const terms = useQuery({ queryKey: ["terms", dealId], queryFn: () => api<Terms[]>(`deals/${dealId}/terms/`) });
  const form = useForm<ProposalValues>({
    resolver: zodResolver(proposalSchema),
    defaultValues: { price: "", currency: "KZT", payment_method: "CASH" },
  });
  const { register, handleSubmit, formState, watch, reset } = form;
  const method = watch("payment_method");

  const propose = useMutation({
    mutationFn: (values: ProposalValues) =>
      send<Terms>(`deals/${dealId}/terms/`, "POST", {
        ...values,
        price: values.price.replace(/\s/g, ""),
        handover_date: values.handover_date || null,
        vacating_date: values.vacating_date || null,
      }),
    onSuccess: () => {
      toast.success(ruApp.room.proposeSent);
      reset();
      queryClient.invalidateQueries({ queryKey: ["terms", dealId] });
      queryClient.invalidateQueries({ queryKey: ["deal", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const approve = useMutation({
    mutationFn: ({ termsId, approved }: { termsId: string; approved: boolean }) =>
      send(`deals/${dealId}/terms/${termsId}/approval/`, "POST", { approved }),
    onSuccess: () => {
      toast.success(ruApp.room.approvalSaved);
      queryClient.invalidateQueries({ queryKey: ["terms", dealId] });
      queryClient.invalidateQueries({ queryKey: ["deal", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (terms.isLoading) return <LoadingState />;
  if (terms.isError) return <ErrorState message={errorText(terms.error)} onRetry={() => terms.refetch()} />;
  const versions = terms.data ?? [];
  const pending = versions.filter((v) => v.status === "PENDING");

  return (
    <section className="space-y-6">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.room.termsHistory}</h2>

      {pending.length > 0 && isParty ? (
        <div className="space-y-3 rounded-xl border border-amber-200 bg-amber-50 p-5">
          <p className="text-sm font-medium text-amber-900">{ruApp.room.approvalTitle}</p>
          {pending.map((v) => (
            <div key={v.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-white p-4">
              <p className="text-sm text-graphite-800">
                {ruApp.room.termsVersion} {v.version_number} · {formatMoney(v.price, v.currency)} ·{" "}
                {ruApp.room.paymentMethods[v.payment_method]}
              </p>
              <div className="flex gap-2">
                <Button size="sm" loading={approve.isPending} onClick={() => approve.mutate({ termsId: v.id, approved: true })}>
                  {ruApp.room.approve}
                </Button>
                <Button size="sm" variant="danger" onClick={() => approve.mutate({ termsId: v.id, approved: false })}>
                  {ruApp.room.rejectTerms}
                </Button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      <div className="space-y-3">
        {versions.map((v) => (
          <details key={v.id} className="rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <summary className="flex cursor-pointer items-center justify-between gap-3 text-sm">
              <span className="font-medium text-graphite-900">
                {ruApp.room.termsVersion} {v.version_number} · {formatMoney(v.price, v.currency)}
              </span>
              <StatusBadge status={v.status} />
            </summary>
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
              <Row label={ruApp.room.paymentMethod} value={ruApp.room.paymentMethods[v.payment_method] ?? v.payment_method} />
              <Row label={ruApp.room.handover} value={formatDate(v.handover_date)} />
              <Row label={ruApp.room.vacating} value={formatDate(v.vacating_date)} />
              {v.payment_conditions ? <Row label={ruApp.room.paymentConditions} value={v.payment_conditions} /> : null}
              {v.deposit_conditions ? <Row label={ruApp.room.depositConditions} value={v.deposit_conditions} /> : null}
              {v.mortgage_details ? <Row label={ruApp.room.mortgageDetails} value={v.mortgage_details} /> : null}
              {v.included_items ? <Row label={ruApp.room.includedItems} value={v.included_items} /> : null}
              {v.additional_conditions ? <Row label={ruApp.room.additionalConditions} value={v.additional_conditions} /> : null}
            </dl>
          </details>
        ))}
        {versions.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.room.noTerms}</p> : null}
      </div>

      {!deal.is_terminal && isParty ? (
        <form
          onSubmit={handleSubmit((values) => propose.mutate(values))}
          noValidate
          className="grid gap-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card sm:grid-cols-2"
        >
          <h3 className="text-sm font-semibold text-graphite-900 sm:col-span-2">{ruApp.room.proposeTitle}</h3>
          <Field label={ru.listing.offerPrice} htmlFor="t-price" error={formState.errors.price?.message}>
            <Input id="t-price" inputMode="numeric" invalid={!!formState.errors.price} {...register("price")} />
          </Field>
          <Field label={ruApp.listings.currency} htmlFor="t-currency">
            <Select id="t-currency" {...register("currency")}>
              <option value="KZT">{ruApp.listings.currencyKzt}</option>
              <option value="USD">{ruApp.listings.currencyUsd}</option>
            </Select>
          </Field>
          <Field label={ruApp.room.paymentMethod} htmlFor="t-method">
            <Select id="t-method" {...register("payment_method")}>
              {PAYMENT_METHODS.map((m) => (
                <option key={m} value={m}>
                  {ruApp.room.paymentMethods[m]}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={ruApp.room.paymentConditions} htmlFor="t-pay">
            <Textarea id="t-pay" rows={2} {...register("payment_conditions")} />
          </Field>
          <Field label={ruApp.room.depositConditions} htmlFor="t-dep">
            <Textarea id="t-dep" rows={2} {...register("deposit_conditions")} />
          </Field>
          {method !== "CASH" ? (
            <Field label={ruApp.room.mortgageDetails} htmlFor="t-mort">
              <Textarea id="t-mort" rows={2} {...register("mortgage_details")} />
            </Field>
          ) : null}
          <Field label={ruApp.room.handover} htmlFor="t-handover">
            <Input id="t-handover" type="date" {...register("handover_date")} />
          </Field>
          <Field label={ruApp.room.vacating} htmlFor="t-vacating">
            <Input id="t-vacating" type="date" {...register("vacating_date")} />
          </Field>
          <Field label={ruApp.room.includedItems} htmlFor="t-items">
            <Textarea id="t-items" rows={2} {...register("included_items")} />
          </Field>
          <Field label={ruApp.room.additionalConditions} htmlFor="t-add">
            <Textarea id="t-add" rows={2} {...register("additional_conditions")} />
          </Field>
          <div className="sm:col-span-2">
            <Button type="submit" loading={propose.isPending}>
              {ru.deal.proposeTerms}
            </Button>
          </div>
        </form>
      ) : null}
    </section>
  );
}

function ParticipantsTab({ deal }: { deal: Deal }) {
  if (deal.participants.length === 0) return <EmptyState title={ruApp.room.participantsEmpty} />;
  return (
    <ul className="divide-y divide-graphite-200 rounded-xl border border-graphite-200 bg-white shadow-card">
      {deal.participants.map((p) => (
        <li key={p.id} className="flex items-center justify-between px-5 py-4 text-sm">
          <span className="font-medium text-graphite-900">{p.user.full_name || p.user.email}</span>
          <span className="text-graphite-500">{ruApp.room.participantRoles[p.role] ?? p.role}</span>
        </li>
      ))}
    </ul>
  );
}

/* ----------------------------------------------------------------- professionals */

/** A party to the deal invites a verified professional. The professional accepts on their own page. */
function InviteProfessional({ dealId }: { dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [professionalId, setProfessionalId] = useState("");
  const [message, setMessage] = useState("");

  const catalog = useQuery({
    queryKey: ["professional-catalog"],
    queryFn: async () => unwrapList(await api<Page<PublicProfessional> | PublicProfessional[]>("professionals/")),
  });
  const sent = useQuery({
    queryKey: ["invitations", dealId],
    queryFn: async () => unwrapList(await api<Page<Invitation> | Invitation[]>(`deals/${dealId}/invitations/`)),
  });

  const invite = useMutation({
    mutationFn: () => api(`deals/${dealId}/invitations/create/`, { method: "POST", json: { professional_id: professionalId, message: message.trim() } }),
    onSuccess: () => {
      toast.success(ruApp.room.inviteSent);
      setProfessionalId("");
      setMessage("");
      queryClient.invalidateQueries({ queryKey: ["invitations", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const professionals = catalog.data ?? [];
  return (
    <div className="space-y-4 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
      <h3 className="text-sm font-semibold text-graphite-900">{ruApp.room.inviteTitle}</h3>
      {professionals.length === 0 ? (
        <p className="text-sm text-graphite-600">{ruApp.room.inviteNone}</p>
      ) : (
        <form
          className="grid gap-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (professionalId) invite.mutate();
          }}
        >
          <Field label={ruApp.room.inviteProfessional} htmlFor="invite-pro">
            <Select id="invite-pro" value={professionalId} onChange={(e) => setProfessionalId(e.target.value)}>
              <option value="">—</option>
              {professionals.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_name} ({ruApp.professional.categories[p.category] ?? p.category})
                </option>
              ))}
            </Select>
          </Field>
          <Field label={ruApp.room.inviteMessage} htmlFor="invite-msg">
            <Textarea id="invite-msg" rows={2} value={message} onChange={(e) => setMessage(e.target.value)} />
          </Field>
          <div className="sm:col-span-2">
            <Button type="submit" size="sm" disabled={!professionalId} loading={invite.isPending}>
              {ruApp.room.inviteSubmit}
            </Button>
          </div>
        </form>
      )}
      {(sent.data ?? []).length > 0 ? (
        <div className="space-y-1">
          <p className="text-xs font-medium text-graphite-700">{ruApp.room.invitationsSent}</p>
          <ul className="space-y-1 text-sm text-graphite-800">
            {(sent.data ?? []).map((inv) => (
              <li key={inv.id}>
                {inv.professional.display_name}: {ruApp.room.invitationStatuses[inv.status] ?? inv.status}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

function ProfessionalsTab({ dealId }: { dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const assignments = useQuery({
    queryKey: ["assignments", dealId],
    queryFn: async () => unwrapList(await api<Page<Assignment> | Assignment[]>(`deals/${dealId}/assignments/`)),
  });

  const act = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "revoke" }) => send(`assignments/${id}/${action}/`, "POST"),
    onSuccess: (_data, vars) => {
      toast.success(vars.action === "approve" ? ruApp.room.assignmentApproved : ruApp.room.assignmentRevoked);
      queryClient.invalidateQueries({ queryKey: ["assignments", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (assignments.isLoading) return <LoadingState />;
  if (assignments.isError) return <ErrorState message={errorText(assignments.error)} onRetry={() => assignments.refetch()} />;
  const items = assignments.data ?? [];

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-graphite-900">{ruApp.room.professionalsTitle}</h2>
        <Link href="/professionals" className="text-sm text-brand-700 hover:underline">
          {ruApp.room.catalogLink}
        </Link>
      </div>
      <InviteProfessional dealId={dealId} />
      {items.length === 0 ? <EmptyState title={ruApp.room.assignmentsEmpty} /> : null}
      <ul className="space-y-3">
        {items.map((a) => (
          <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <div className="space-y-1">
              <p className="font-medium text-graphite-900">{a.professional.display_name}</p>
              <p className="text-xs text-graphite-500">{ruApp.professional.categories[a.professional.category] ?? a.professional.category}</p>
              <StatusBadge status={a.status} />
            </div>
            {a.revoked_at ? null : (
              <div className="flex gap-2">
                {a.status === "PENDING_APPROVAL" ? (
                  <Button size="sm" variant="secondary" loading={act.isPending} onClick={() => act.mutate({ id: a.id, action: "approve" })}>
                    {ruApp.room.assignmentApprove}
                  </Button>
                ) : null}
                <Button size="sm" variant="danger" onClick={() => act.mutate({ id: a.id, action: "revoke" })}>
                  {ruApp.room.assignmentRevoke}
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

/* ----------------------------------------------------------------- documents */

const uploadSchema = z.object({
  category: z.string().min(1, ruApp.common.selectPlaceholder),
  title: z.string().max(200).optional(),
});
type UploadValues = z.infer<typeof uploadSchema>;

type ApprovalRow = DealDocument["approvals"][number];

/** Shows who must approve a deal document and what each participant decided. */
function ApprovalBoard({
  doc,
  meId,
  busy,
  onDecide,
}: {
  doc: DealDocument;
  meId: string | undefined;
  busy: boolean;
  onDecide: (status: "APPROVED" | "NEEDS_CHANGES") => void;
}) {
  const rows: ApprovalRow[] = doc.approvals ?? [];
  const required = rows.filter((r) => r.required);
  const done = required.filter((r) => r.decision === "APPROVED").length;
  const isUploader = !!meId && doc.uploaded_by === meId;
  const mine = rows.find((r) => r.user_id === meId);
  const canDecide = !!meId && !isUploader && (!!mine || required.length === 0);
  const allApproved = required.length > 0 && done === required.length;

  return (
    <div className="space-y-3 rounded-lg border border-graphite-200 bg-graphite-50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-medium text-graphite-900">{ruApp.documents.approvalTitle}</p>
        {required.length > 0 ? (
          <p className="text-xs text-graphite-600">{ruApp.documents.approvalProgress(done, required.length)}</p>
        ) : null}
      </div>

      {required.length === 0 ? (
        <p className="text-sm text-graphite-600">{ruApp.documents.approvalNoParties}</p>
      ) : (
        <ul className="divide-y divide-graphite-200">
          {rows.map((r) => (
            <li key={r.user_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span>
                <span className="font-medium text-graphite-900">{r.full_name}</span>
                <span className="text-graphite-500"> · {ruApp.documents.approvalRoles[r.role] ?? r.role}</span>
                {r.user_id === meId ? <span className="text-graphite-500"> (вы)</span> : null}
              </span>
              <span
                className={cn(
                  "text-xs",
                  r.decision === "APPROVED" && "font-medium text-emerald-700",
                  r.decision === "NEEDS_CHANGES" && "font-medium text-red-700",
                  !r.decision && "text-graphite-500",
                )}
              >
                {r.decision ? ruApp.documents.approvalDecisions[r.decision] : ruApp.documents.approvalWaiting}
              </span>
            </li>
          ))}
        </ul>
      )}

      {allApproved ? <p className="text-xs font-medium text-emerald-700">{ruApp.documents.approvalComplete}</p> : null}
      {isUploader ? <p className="text-xs text-graphite-600">{ruApp.documents.approvalUploaderNote}</p> : null}

      {canDecide ? (
        <div className="space-y-2">
          {mine?.decision ? <p className="text-xs text-graphite-600">{ruApp.documents.approvalYourDecision}</p> : null}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" loading={busy} onClick={() => onDecide("APPROVED")}>
              {ruApp.room.documentApprove}
            </Button>
            <Button size="sm" variant="ghost" loading={busy} onClick={() => onDecide("NEEDS_CHANGES")}>
              {ruApp.room.documentNeedsChanges}
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function DocumentsTab({ dealId }: { dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const me = useMe();
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState("");
  const docs = useQuery({ queryKey: ["documents", dealId], queryFn: () => api<DealDocument[]>(`deals/${dealId}/documents/`) });
  const form = useForm<UploadValues>({ resolver: zodResolver(uploadSchema), defaultValues: { category: "", title: "" } });

  const upload = useMutation({
    mutationFn: (values: UploadValues) => {
      const fd = new FormData();
      fd.append("file", file as File);
      fd.append("category", values.category);
      fd.append("title", values.title ?? "");
      return api(`deals/${dealId}/documents/`, { method: "POST", form: fd });
    },
    onSuccess: () => {
      toast.success(ruApp.room.documentUploaded);
      setFile(null);
      form.reset({ category: "", title: "" });
      queryClient.invalidateQueries({ queryKey: ["documents", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const review = useMutation({
    mutationFn: ({ docId, status }: { docId: string; status: string }) => send(`documents/${docId}/review/`, "POST", { status }),
    onSuccess: () => {
      toast.success(ruApp.room.documentReviewed);
      queryClient.invalidateQueries({ queryKey: ["documents", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  async function download(docId: string, versionId: string) {
    // Open the tab on click so the browser does not block it; point it at the file once the link is issued.
    const tab = window.open("about:blank", "_blank");
    try {
      const { url } = await send<{ url: string }>(`documents/${docId}/versions/${versionId}/download-link/`, "POST");
      if (tab) tab.location.href = mediaUrl(url) ?? "about:blank";
    } catch (error) {
      tab?.close();
      toast.error(errorText(error));
    }
  }

  if (docs.isLoading) return <LoadingState />;
  if (docs.isError) return <ErrorState message={errorText(docs.error)} onRetry={() => docs.refetch()} />;
  const items = docs.data ?? [];

  return (
    <section className="space-y-6">
      <form
        onSubmit={form.handleSubmit((values) => {
          if (!file) {
            setFileError(ruApp.room.fileRequired);
            return;
          }
          setFileError("");
          upload.mutate(values);
        })}
        noValidate
        className="grid gap-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card sm:grid-cols-3"
      >
        <Field label={ruApp.room.documentCategory} htmlFor="d-cat" error={form.formState.errors.category?.message}>
          <Select id="d-cat" invalid={!!form.formState.errors.category} {...form.register("category")}>
            <option value="">{ruApp.common.selectPlaceholder}</option>
            {Object.entries(ruApp.documents.categories).map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label={ruApp.room.documentTitle} htmlFor="d-title">
          <Input id="d-title" {...form.register("title")} />
        </Field>
        <Field label={ruApp.room.documentFile} htmlFor="d-file" error={fileError} hint={ruApp.room.documentFileHint}>
          <input
            id="d-file"
            type="file"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="block w-full text-sm text-graphite-600 file:mr-3 file:rounded-lg file:border-0 file:bg-graphite-100 file:px-3 file:py-2 file:text-sm"
          />
        </Field>
        <div className="sm:col-span-3">
          <Button type="submit" loading={upload.isPending}>
            {ruApp.room.documentUpload}
          </Button>
        </div>
      </form>

      {items.length === 0 ? <EmptyState title={ruApp.room.documentsEmpty} /> : null}
      <ul className="space-y-3">
        {items.map((doc) => (
          <li key={doc.id} className="space-y-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-medium text-graphite-900">{doc.title || ruApp.documents.categories[doc.category]}</p>
                <p className="text-xs text-graphite-500">{ruApp.documents.categories[doc.category] ?? doc.category}</p>
              </div>
              <span className="text-xs text-graphite-600">{ruApp.documents.reviewStatus[doc.review_status] ?? doc.review_status}</span>
            </div>
            {doc.review_comment ? <p className="text-sm text-graphite-600">{doc.review_comment}</p> : null}
            <ApprovalBoard
              doc={doc}
              meId={me.data?.id}
              busy={review.isPending}
              onDecide={(status) => review.mutate({ docId: doc.id, status })}
            />
            {doc.latest_version ? (
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" onClick={() => download(doc.id, doc.latest_version!.id)}>
                  {ruApp.room.documentDownload} · {doc.latest_version.original_filename}
                </Button>
              </div>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}

/* ----------------------------------------------------------------- verification */

function VerificationTab({ deal }: { deal: Deal }) {
  const listing = useQuery({
    queryKey: ["listing", deal.listing_id],
    queryFn: () => api<ListingDetail>(`listings/${deal.listing_id}/`),
  });
  if (listing.isLoading) return <LoadingState />;
  if (listing.isError) return <ErrorState message={errorText(listing.error)} onRetry={() => listing.refetch()} />;
  const l = listing.data!;
  return (
    <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.room.verificationTitle}</h2>
      <div className="flex items-center gap-3 text-sm">
        <span className="text-graphite-600">{ruApp.room.verificationStatus}:</span>
        <StatusBadge status={l.verification_status} />
      </div>
      <p className="text-sm text-graphite-600">{ruApp.room.verificationNote}</p>
      <p className="text-sm text-graphite-600">
        {l.property.address}, {l.property.district}, {l.property.city}
      </p>
    </section>
  );
}

/* ----------------------------------------------------------------- checklist */

const taskSchema = z.object({
  stage: z.string().min(1),
  title: z.string().trim().min(1, ruApp.room.taskTitleRequired).max(200),
  mandatory: z.boolean(),
});
type TaskValues = z.infer<typeof taskSchema>;

function ChecklistTab({ dealId }: { dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const tasks = useQuery({
    queryKey: ["tasks", dealId],
    queryFn: async () => unwrapList(await api<DealTask[] | Page<DealTask>>(`deals/${dealId}/tasks/`)),
  });
  const status = useQuery({ queryKey: ["completion", dealId], queryFn: () => api<CompletionStatus>(`deals/${dealId}/completion/`) });
  const form = useForm<TaskValues>({
    resolver: zodResolver(taskSchema),
    defaultValues: { stage: TASK_STAGES[0], title: "", mandatory: true },
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["tasks", dealId] });
    queryClient.invalidateQueries({ queryKey: ["completion", dealId] });
    queryClient.invalidateQueries({ queryKey: ["deal", dealId] });
  };

  const complete = useMutation({
    mutationFn: (taskId: string) => send(`deals/${dealId}/tasks/${taskId}/complete/`, "POST"),
    onSuccess: () => {
      toast.success(ruApp.room.taskDone);
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const create = useMutation({
    mutationFn: (values: TaskValues) => send(`deals/${dealId}/tasks/`, "POST", values),
    onSuccess: () => {
      toast.success(ruApp.room.taskCreated);
      form.reset({ stage: TASK_STAGES[0], title: "", mandatory: true });
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const confirm = useMutation({
    mutationFn: () => send<{ status: string }>(`deals/${dealId}/completion/confirm/`, "POST"),
    onSuccess: (res) => {
      toast.success(res.status === "COMPLETED" ? ru.status.COMPLETED : ruApp.room.completionConfirmedBy);
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (tasks.isLoading || status.isLoading) return <LoadingState />;
  if (tasks.isError) return <ErrorState message={errorText(tasks.error)} onRetry={() => tasks.refetch()} />;
  const items = tasks.data ?? [];
  const groups = TASK_STAGES.map((stage) => ({ stage, items: items.filter((t) => t.stage === stage) })).filter(
    (g) => g.items.length > 0,
  );

  return (
    <section className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div className="space-y-5">
        {groups.length === 0 ? <EmptyState title={ruApp.room.tasksEmpty} /> : null}
        {groups.map((group) => (
          <div key={group.stage} className="space-y-2">
            <h2 className="text-sm font-semibold text-graphite-800">
              {ruApp.checklist.stages[group.stage] ?? group.stage}
              {status.data?.stages[group.stage] ? (
                <span className="ml-2 text-xs font-normal text-brand-700">{ruApp.room.stageDone}</span>
              ) : null}
            </h2>
            <ul className="divide-y divide-graphite-200 rounded-xl border border-graphite-200 bg-white shadow-card">
              {group.items.map((task) => (
                <li key={task.id} className="flex items-center justify-between gap-3 px-5 py-3 text-sm">
                  <span className={cn(task.status === "DONE" ? "text-graphite-400 line-through" : "text-graphite-900")}>
                    {task.title}
                    {task.mandatory ? null : <span className="ml-2 text-xs text-graphite-400">({ruApp.common.optional})</span>}
                  </span>
                  {task.status === "DONE" ? (
                    <span className="text-xs text-brand-700">{ru.status.COMPLETED}</span>
                  ) : (
                    <Button size="sm" variant="secondary" onClick={() => complete.mutate(task.id)}>
                      {ru.deal.completeTask}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <aside className="space-y-6">
        <div className="space-y-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card">
          <h2 className="text-sm font-semibold text-graphite-900">{ruApp.room.completionStatusTitle}</h2>
          {status.data && status.data.blockers.length > 0 ? (
            <div>
              <p className="text-xs text-graphite-500">{ru.deal.completionBlocked}</p>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-graphite-700">
                {status.data.blockers.map((code) => (
                  <li key={code}>{ruApp.checklist.blockers[code] ?? code}</li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="text-sm text-graphite-600">{ruApp.room.confirmCompletionHint}</p>
          )}
          <Button className="w-full" loading={confirm.isPending} onClick={() => confirm.mutate()}>
            {ru.deal.confirmCompletion}
          </Button>
        </div>

        <form
          onSubmit={form.handleSubmit((values) => create.mutate(values))}
          noValidate
          className="space-y-3 rounded-xl border border-graphite-200 bg-white p-5 shadow-card"
        >
          <h2 className="text-sm font-semibold text-graphite-900">{ruApp.room.newTaskTitle}</h2>
          <Field label={ruApp.room.taskStage} htmlFor="task-stage">
            <Select id="task-stage" {...form.register("stage")}>
              {TASK_STAGES.map((s) => (
                <option key={s} value={s}>
                  {ruApp.checklist.stages[s]}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={ruApp.room.taskTitle} htmlFor="task-title" error={form.formState.errors.title?.message}>
            <Input id="task-title" invalid={!!form.formState.errors.title} {...form.register("title")} />
          </Field>
          <label className="flex items-center gap-2 text-sm text-graphite-700">
            <input type="checkbox" {...form.register("mandatory")} className="h-4 w-4 rounded border-graphite-300" />
            {ruApp.room.taskMandatory}
          </label>
          <Button type="submit" variant="secondary" className="w-full" loading={create.isPending}>
            {ru.common.save}
          </Button>
        </form>
      </aside>
    </section>
  );
}

/* ----------------------------------------------------------------- activity + comments */

const commentSchema = z.object({ body: z.string().trim().min(1, ruApp.room.commentRequired).max(2000) });

/** A short human detail for an event: the terms version, the new stage, the reason. */
function activityDetail(a: DealActivity): string | null {
  const p = a.payload as Record<string, unknown>;
  if (typeof p.version === "number") return `${ruApp.room.versionDetail} v${p.version}`;
  if (typeof p.to === "string") return `${ruApp.room.stageDetail}: ${ru.status[p.to as keyof typeof ru.status] ?? p.to}`;
  if (typeof p.title === "string") return p.title;
  if (typeof p.reason === "string" && p.reason) return `${ruApp.room.reasonDetail}: ${p.reason}`;
  return null;
}

function ActivityTab({ dealId }: { dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const activity = useQuery({
    queryKey: ["activity", dealId],
    queryFn: async () => unwrapList(await api<Page<DealActivity> | DealActivity[]>(`deals/${dealId}/activity/`)),
  });
  const comments = useQuery({ queryKey: ["comments", dealId], queryFn: () => api<DealComment[]>(`deals/${dealId}/comments/`) });
  const form = useForm<{ body: string }>({ resolver: zodResolver(commentSchema), defaultValues: { body: "" } });

  const post = useMutation({
    mutationFn: (values: { body: string }) => send(`deals/${dealId}/comments/`, "POST", values),
    onSuccess: () => {
      form.reset({ body: "" });
      queryClient.invalidateQueries({ queryKey: ["comments", dealId] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (activity.isLoading || comments.isLoading) return <LoadingState />;
  if (activity.isError) return <ErrorState message={errorText(activity.error)} onRetry={() => activity.refetch()} />;
  const events = activity.data ?? [];

  return (
    <section className="grid gap-6 lg:grid-cols-2">
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-graphite-900">{ruApp.room.tabsActivity}</h2>
        {events.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.room.activityEmpty}</p> : null}
        <ul className="space-y-2">
          {events.map((a) => (
            <li key={a.id} className="rounded-lg border border-graphite-200 bg-white p-3 text-sm">
              <p className="font-medium text-graphite-900">{ruApp.room.actions[a.action] ?? ruApp.room.unknownEvent}</p>
              {activityDetail(a) ? <p className="text-graphite-700">{activityDetail(a)}</p> : null}
              <p className="text-xs text-graphite-500">
                {a.actor?.full_name || a.actor?.email || ruApp.room.systemActor} · {formatDateTime(a.created_at)}
              </p>
            </li>
          ))}
        </ul>
      </div>

      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-graphite-900">{ru.deal.comments}</h2>
        <ul className="space-y-2">
          {(comments.data ?? []).map((c) => (
            <li key={c.id} className="rounded-lg border border-graphite-200 bg-white p-3 text-sm">
              <p className="text-graphite-800">{c.body}</p>
              <p className="mt-1 text-xs text-graphite-500">
                {c.author.full_name || c.author.email} · {formatDateTime(c.created_at)}
              </p>
            </li>
          ))}
          {(comments.data ?? []).length === 0 ? <li className="text-sm text-graphite-600">{ruApp.room.commentsEmpty}</li> : null}
        </ul>
        <form onSubmit={form.handleSubmit((values) => post.mutate(values))} noValidate className="space-y-2">
          <Field label={ru.deal.addComment} htmlFor="comment" error={form.formState.errors.body?.message}>
            <Textarea
              id="comment"
              rows={3}
              placeholder={ruApp.room.commentPlaceholder}
              invalid={!!form.formState.errors.body}
              {...form.register("body")}
            />
          </Field>
          <Button type="submit" loading={post.isPending}>
            {ru.deal.addComment}
          </Button>
        </form>
      </div>
    </section>
  );
}

/* ----------------------------------------------------------------- payment */

/* ----------------------------------------------------------------- dispute */

type DisputeProposalRow = {
  id: string;
  user: { id: string; full_name: string };
  role: string;
  fault: string;
  comment: string;
  created_at: string;
};

function DisputeTab({ deal, dealId }: { deal: Deal; dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const me = useMe();
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState("");
  const [fault, setFault] = useState("");
  const [comment, setComment] = useState("");
  const [adminReason, setAdminReason] = useState("");
  const [adminFault, setAdminFault] = useState("");

  const proposals = useQuery({
    queryKey: ["dispute-proposals", dealId],
    queryFn: () => api<DisputeProposalRow[]>(`deals/${dealId}/dispute/proposal/`),
    enabled: deal.status === "DISPUTED",
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["deal", dealId] });
    queryClient.invalidateQueries({ queryKey: ["dispute-proposals", dealId] });
    queryClient.invalidateQueries({ queryKey: ["payments", dealId] });
    queryClient.invalidateQueries({ queryKey: ["activity", dealId] });
  };

  const open = useMutation({
    mutationFn: (text: string) => send(`deals/${dealId}/transition/`, "POST", { status: "DISPUTED", reason: text }),
    onSuccess: () => {
      toast.success(ruApp.dispute.opened);
      setReason("");
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const propose = useMutation({
    mutationFn: () => send(`deals/${dealId}/dispute/proposal/`, "POST", { fault, comment }),
    onSuccess: () => {
      toast.success(ruApp.dispute.proposalSent);
      setComment("");
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const cancel = useMutation({
    mutationFn: () => send(`deals/${dealId}/dispute/cancel/`, "POST", { reason: adminReason, fault: adminFault }),
    onSuccess: () => {
      toast.success(ruApp.dispute.cancelled);
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const resume = useMutation({
    mutationFn: () => send(`deals/${dealId}/dispute/resume/`, "POST"),
    onSuccess: () => {
      toast.success(ruApp.dispute.resumed);
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const myId = me.data?.id;
  const isAdmin = !!me.data?.roles.includes("ADMIN");
  const isParty = myId === deal.buyer.id || myId === deal.seller.id;

  if (deal.status !== "DISPUTED") {
    if (deal.is_terminal || !isParty) {
      return (
        <section className="rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
          <p className="text-sm text-graphite-600">{ruApp.dispute.notDisputed}</p>
        </section>
      );
    }
    return (
      <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
        <h2 className="text-base font-semibold text-graphite-900">{ruApp.dispute.openTitle}</h2>
        <p className="text-sm text-graphite-600">{ruApp.dispute.openHint}</p>
        <Field label={ruApp.dispute.reasonLabel} htmlFor="dispute-reason" error={reasonError}>
          <Textarea id="dispute-reason" value={reason} onChange={(e) => setReason(e.target.value)} invalid={!!reasonError} />
        </Field>
        <Button
          variant="danger"
          loading={open.isPending}
          onClick={() => {
            if (!reason.trim()) {
              setReasonError(ruApp.dispute.reasonRequired);
              return;
            }
            setReasonError("");
            open.mutate(reason.trim());
          }}
        >
          {ruApp.dispute.openButton}
        </Button>
      </section>
    );
  }

  const rows = proposals.data ?? [];

  return (
    <div className="space-y-4">
      <section className="space-y-3 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
        <h2 className="text-base font-semibold text-graphite-900">{ruApp.dispute.title}</h2>
        {deal.dispute_reason ? (
          <p className="text-sm text-graphite-700">
            <span className="font-medium">{ruApp.dispute.reason}:</span> {deal.dispute_reason}
          </p>
        ) : null}
        <div className="space-y-2">
          <p className="text-sm font-medium text-graphite-900">{ruApp.dispute.proposalsTitle}</p>
          {rows.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.dispute.proposalsEmpty}</p> : null}
          <ul className="divide-y divide-graphite-200">
            {rows.map((r) => (
              <li key={r.id} className="py-2 text-sm">
                <span className="font-medium text-graphite-900">{r.user.full_name}</span>
                <span className="text-graphite-500"> · {ruApp.dispute.roles[r.role] ?? r.role}</span>
                <span className="text-graphite-700"> → {ruApp.dispute.faults[r.fault] ?? r.fault}</span>
                {r.comment ? <p className="text-xs text-graphite-600">{r.comment}</p> : null}
              </li>
            ))}
          </ul>
        </div>
      </section>

      {isParty ? (
        <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
          <h3 className="text-sm font-semibold text-graphite-900">{ruApp.dispute.proposalTitle}</h3>
          <p className="text-xs text-graphite-500">{ruApp.dispute.proposalHint}</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={ruApp.dispute.faultLabel} htmlFor="dispute-fault">
              <Select id="dispute-fault" value={fault} onChange={(e) => setFault(e.target.value)}>
                <option value="">{ruApp.common.selectPlaceholder}</option>
                {Object.entries(ruApp.dispute.faults).map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label={ruApp.dispute.commentLabel} htmlFor="dispute-comment">
              <Textarea id="dispute-comment" value={comment} onChange={(e) => setComment(e.target.value)} />
            </Field>
          </div>
          <Button size="sm" disabled={!fault} loading={propose.isPending} onClick={() => propose.mutate()}>
            {ruApp.dispute.proposalButton}
          </Button>
        </section>
      ) : null}

      {isAdmin ? (
        <section className="space-y-4 rounded-xl border border-red-200 bg-white p-6 shadow-card">
          <h3 className="text-sm font-semibold text-graphite-900">{ruApp.dispute.adminTitle}</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={ruApp.dispute.faultLabel} htmlFor="admin-fault">
              <Select id="admin-fault" value={adminFault} onChange={(e) => setAdminFault(e.target.value)}>
                <option value="">{ruApp.common.selectPlaceholder}</option>
                {Object.entries(ruApp.dispute.faults).map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label={ruApp.dispute.adminCancelReason} htmlFor="admin-reason">
              <Textarea id="admin-reason" value={adminReason} onChange={(e) => setAdminReason(e.target.value)} />
            </Field>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="danger"
              size="sm"
              disabled={!adminFault || !adminReason.trim()}
              loading={cancel.isPending}
              onClick={() => {
                if (window.confirm(ruApp.dispute.adminCancelConfirm)) cancel.mutate();
              }}
            >
              {ruApp.dispute.adminCancelButton}
            </Button>
            <Button size="sm" variant="secondary" loading={resume.isPending} onClick={() => resume.mutate()}>
              {ruApp.dispute.adminResumeButton}
            </Button>
          </div>
        </section>
      ) : null}
    </div>
  );
}

/* ----------------------------------------------------------------- payments */

function PaymentsSection({ deal, dealId }: { deal: Deal; dealId: string }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const me = useMe();
  const payments = useQuery({ queryKey: ["payments", dealId], queryFn: () => api<DealPayment[]>(`deals/${dealId}/payments/`) });
  const [files, setFiles] = useState<Record<string, File | null>>({});

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["payments", dealId] });
    queryClient.invalidateQueries({ queryKey: ["deal", dealId] });
    queryClient.invalidateQueries({ queryKey: ["documents", dealId] });
  };

  // Upload the receipt as a deal document, then mark the payment with it.
  const markPaid = useMutation({
    mutationFn: async ({ paymentId, kind, file }: { paymentId: string; kind: string; file: File }) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", "PAYMENT_RECEIPT");
      fd.append("title", `${ruApp.payments.kinds[kind] ?? kind}: квитанция`);
      const version = await api<{ id: string }>(`deals/${dealId}/documents/`, { method: "POST", form: fd });
      return send(`deals/${dealId}/payments/${paymentId}/claim/`, "POST", { receipt_version_id: version.id });
    },
    onSuccess: (_data, vars) => {
      toast.success(ruApp.payments.marked);
      setFiles((prev) => ({ ...prev, [vars.paymentId]: null }));
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const confirm = useMutation({
    mutationFn: (paymentId: string) => send(`deals/${dealId}/payments/${paymentId}/confirm/`, "POST"),
    onSuccess: () => {
      toast.success(ruApp.payments.confirmed);
      refresh();
    },
    onError: (error) => toast.error(errorText(error)),
  });

  if (payments.isLoading) return <LoadingState />;
  if (payments.isError) return <ErrorState message={errorText(payments.error)} onRetry={() => payments.refetch()} />;

  const list = payments.data ?? [];
  const myId = me.data?.id;
  const isAdmin = !!me.data?.roles.includes("ADMIN");
  const depositPending = deal.status === "TERMS_AGREEMENT" && !deal.deposit_confirmed_at && !!deal.deposit_due_at;

  return (
    <div className="space-y-4">
      <h3 className="text-sm font-semibold text-graphite-900">{ruApp.payments.title}</h3>
      {depositPending ? (
        <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          {ruApp.payments.depositDue(formatDateTime(deal.deposit_due_at as string))}
        </p>
      ) : null}
      <p className="text-xs text-graphite-500">{ruApp.payments.fee}</p>
      {list.length === 0 ? <p className="text-sm text-graphite-600">{ruApp.payments.empty}</p> : null}

      <ul className="space-y-3">
        {list.map((p) => {
          const isPayer = p.payer.id === myId;
          const canConfirm = p.status === "CLAIMED" && (p.payee ? p.payee.id === myId || isAdmin : isAdmin);
          const file = files[p.id] ?? null;
          return (
            <li key={p.id} className="space-y-2 rounded-lg border border-graphite-200 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-graphite-900">
                    {ruApp.payments.kinds[p.kind] ?? p.kind} · {formatMoney(Number(p.amount), "KZT")}
                  </p>
                  <p className="text-xs text-graphite-500">
                    {p.payer.full_name} → {p.payee ? p.payee.full_name : ruApp.payments.platform}
                  </p>
                </div>
                <span className="text-xs text-graphite-600">{ruApp.payments.statuses[p.status] ?? p.status}</span>
              </div>
              {p.receipt_title ? (
                <p className="text-xs text-graphite-600">
                  {ruApp.payments.receiptLabel} {p.receipt_title}
                </p>
              ) : null}

              {p.status === "OBLIGATION" && isPayer ? (
                <div className="flex flex-wrap items-end gap-2">
                  <Field label={ruApp.payments.receiptFile} htmlFor={`receipt-${p.id}`} hint={ruApp.payments.receiptHint}>
                    <input
                      id={`receipt-${p.id}`}
                      type="file"
                      onChange={(e) => setFiles((prev) => ({ ...prev, [p.id]: e.target.files?.[0] ?? null }))}
                      className="block w-full text-sm text-graphite-600 file:mr-3 file:rounded-lg file:border-0 file:bg-graphite-100 file:px-3 file:py-2 file:text-sm"
                    />
                  </Field>
                  <Button
                    size="sm"
                    disabled={!file}
                    loading={markPaid.isPending}
                    onClick={() => file && markPaid.mutate({ paymentId: p.id, kind: p.kind, file })}
                  >
                    {ruApp.payments.markPaid}
                  </Button>
                </div>
              ) : null}

              {canConfirm ? (
                <Button size="sm" variant="secondary" loading={confirm.isPending} onClick={() => confirm.mutate(p.id)}>
                  {ruApp.payments.confirmReceived}
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function PaymentTab({ terms, deal, dealId }: { terms: Terms | null; deal: Deal; dealId: string }) {
  return (
    <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <h2 className="text-base font-semibold text-graphite-900">{ruApp.room.paymentTitle}</h2>
      <p className="rounded-lg bg-graphite-100 px-3 py-2 text-sm text-graphite-700">{ruApp.room.paymentNotice}</p>
      <PaymentsSection deal={deal} dealId={dealId} />
      {terms ? (
        <dl className="grid gap-4 text-sm sm:grid-cols-2">
          <Row label={ruApp.room.paymentMethod} value={ruApp.room.paymentMethods[terms.payment_method] ?? terms.payment_method} />
          <Row label={ru.listing.offerPrice} value={formatMoney(terms.price, terms.currency)} />
          {terms.payment_conditions ? <Row label={ruApp.room.paymentConditions} value={terms.payment_conditions} /> : null}
          {terms.deposit_conditions ? <Row label={ruApp.room.depositConditions} value={terms.deposit_conditions} /> : null}
          {terms.mortgage_details ? <Row label={ruApp.room.mortgageDetails} value={terms.mortgage_details} /> : null}
        </dl>
      ) : (
        <p className="text-sm text-graphite-600">{ruApp.room.noTerms}</p>
      )}
    </section>
  );
}
