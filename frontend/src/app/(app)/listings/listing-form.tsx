"use client";

import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { api, ApiError } from "@/lib/api-client";
import { ListingDetail } from "@/lib/types";
import { ALMATY_DISTRICTS, CITY_ALMATY, MAX_BUILDING_YEAR } from "@/lib/almaty";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { useToast } from "@/components/ui/toast";

const requiredNumber = (message: string) =>
  z.string().min(1, message).refine((v) => Number(v.replace(/\s/g, "").replace(",", ".")) > 0, message);

const optionalNumber = z.string().optional();

const createSchema = z.object({
  publisher_type: z.enum(["OWNER", "REALTOR", "REPRESENTATIVE"]),
  contact_person: z.string().trim().min(2, ruApp.listings.required).max(150),
  contact_phone: z.string().trim().min(5, ruApp.listings.required).max(20),
  price: requiredNumber(ruApp.listings.priceInvalid),
  currency: z.enum(["KZT", "USD"]),
  description: z.string().max(5000).optional(),
  district: z.enum(ALMATY_DISTRICTS, { errorMap: () => ({ message: ruApp.listings.required }) }),
  address: z.string().trim().min(5, ruApp.listings.required).max(255),
  rooms: requiredNumber(ruApp.listings.roomsInvalid),
  total_area: requiredNumber(ruApp.listings.areaInvalid),
  living_area: optionalNumber,
  kitchen_area: optionalNumber,
  floor: requiredNumber(ruApp.listings.floorInvalid),
  total_floors: requiredNumber(ruApp.listings.floorInvalid),
  building_year: z
    .string()
    .refine((v) => {
      if (v.trim() === "") return true;
      const year = Number(v);
      return Number.isInteger(year) && year >= 1800 && year <= MAX_BUILDING_YEAR;
    }, ruApp.listings.buildingYearInvalid),
  building_type: z.enum(["BRICK", "PANEL", "MONOLITH", "OTHER"]),
  condition: z.enum(["NEW_RENOVATION", "GOOD", "NEEDS_RENOVATION", "ROUGH"]),
}).superRefine((v, ctx) => {
  const floor = Number(v.floor);
  const total = Number(v.total_floors);
  if (floor > 0 && total > 0 && floor > total) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["floor"], message: ruApp.listings.floorAboveTotal });
  }
});
type CreateValues = z.infer<typeof createSchema>;

const editSchema = z.object({
  price: requiredNumber(ruApp.listings.priceInvalid),
  currency: z.enum(["KZT", "USD"]),
  description: z.string().max(5000).optional(),
  contact_person: z.string().trim().min(2, ruApp.listings.required).max(150),
  contact_phone: z.string().trim().min(5, ruApp.listings.required).max(20),
});
type EditValues = z.infer<typeof editSchema>;

const num = (value: string | undefined) => (value && value.trim() !== "" ? Number(value.replace(/\s/g, "").replace(",", ".")) : null);

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : ruApp.common.saveFailed;
}

/** Create form: the listing and its property in one request. */
export function CreateListingForm() {
  const router = useRouter();
  const toast = useToast();
  const queryClient = useQueryClient();
  const form = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: {
      publisher_type: "OWNER",
      contact_person: "",
      contact_phone: "",
      price: "",
      currency: "KZT",
      description: "",
      district: undefined, // no district until the user picks one; the schema reports it as required
      address: "",
      rooms: "",
      total_area: "",
      living_area: "",
      kitchen_area: "",
      floor: "",
      total_floors: "",
      building_year: "",
      building_type: "BRICK",
      condition: "GOOD",
    },
  });
  const { register, handleSubmit, formState } = form;
  const e = formState.errors;

  const create = useMutation({
    mutationFn: (v: CreateValues) =>
      api<{ id: string }>("listings/create/", {
        method: "POST",
        json: {
          publisher_type: v.publisher_type,
          contact_person: v.contact_person,
          contact_phone: v.contact_phone,
          price: num(v.price),
          currency: v.currency,
          description: v.description ?? "",
          property: {
            property_type: "APARTMENT",
            district: v.district,
            address: v.address,
            rooms: num(v.rooms),
            total_area: num(v.total_area),
            living_area: num(v.living_area ?? ""),
            kitchen_area: num(v.kitchen_area ?? ""),
            floor: num(v.floor),
            total_floors: num(v.total_floors),
            building_year: num(v.building_year ?? ""),
            building_type: v.building_type,
            condition: v.condition,
          },
        },
      }),
    onSuccess: (listing) => {
      toast.success(ruApp.listings.created);
      queryClient.invalidateQueries({ queryKey: ["listings-mine"] });
      router.push(`/listings/${listing.id}/edit`);
    },
    onError: (error) => toast.error(errorText(error)),
  });

  const fieldError = (name: keyof CreateValues) => e[name]?.message as string | undefined;

  return (
    <form onSubmit={handleSubmit((v) => create.mutate(v))} noValidate className="space-y-8">
      <Section title={ruApp.listings.contactSection}>
        <Field label={ruApp.listings.publisherType} htmlFor="publisher_type">
          <Select id="publisher_type" {...register("publisher_type")}>
            {Object.entries(ruApp.listings.fields).map(([code, label]) => (
              <option key={code} value={code}>{label}</option>
            ))}
          </Select>
        </Field>
        <Field label={ruApp.listings.contactPerson} htmlFor="contact_person" error={fieldError("contact_person")}>
          <Input id="contact_person" invalid={!!e.contact_person} {...register("contact_person")} />
        </Field>
        <Field label={ruApp.listings.contactPhone} htmlFor="contact_phone" error={fieldError("contact_phone")}>
          <Input id="contact_phone" invalid={!!e.contact_phone} {...register("contact_phone")} />
        </Field>
        <Field label={ruApp.listings.price} htmlFor="price" error={fieldError("price")}>
          <Input id="price" inputMode="numeric" invalid={!!e.price} {...register("price")} />
        </Field>
        <Field label={ruApp.listings.currency} htmlFor="currency">
          <Select id="currency" {...register("currency")}>
            <option value="KZT">{ruApp.listings.currencyKzt}</option>
            <option value="USD">{ruApp.listings.currencyUsd}</option>
          </Select>
        </Field>
        <Field label={ruApp.listings.description} htmlFor="description" error={fieldError("description")}>
          <Textarea id="description" rows={5} invalid={!!e.description} {...register("description")} />
        </Field>
      </Section>

      <Section title={ruApp.listings.propertySection}>
        <Field label={ruApp.listings.city} htmlFor="city">
          <Input id="city" value={CITY_ALMATY} disabled readOnly />
        </Field>
        <Field label={ruApp.listings.district} htmlFor="district" error={fieldError("district")}>
          <Select id="district" invalid={!!e.district} {...register("district")}>
            <option value="">{ruApp.listings.chooseDistrict}</option>
            {ALMATY_DISTRICTS.map((d) => <option key={d} value={d}>{d}</option>)}
          </Select>
        </Field>
        <Field label={ruApp.listings.address} htmlFor="address" error={fieldError("address")}>
          <Input id="address" invalid={!!e.address} {...register("address")} />
        </Field>
        <Field label={ruApp.listings.rooms} htmlFor="rooms" error={fieldError("rooms")}>
          <Input id="rooms" inputMode="numeric" invalid={!!e.rooms} {...register("rooms")} />
        </Field>
        <Field label={ruApp.listings.totalArea} htmlFor="total_area" error={fieldError("total_area")}>
          <Input id="total_area" inputMode="decimal" invalid={!!e.total_area} {...register("total_area")} />
        </Field>
        <Field label={ruApp.listings.livingArea} htmlFor="living_area" error={fieldError("living_area")}>
          <Input id="living_area" inputMode="decimal" {...register("living_area")} />
        </Field>
        <Field label={ruApp.listings.kitchenArea} htmlFor="kitchen_area" error={fieldError("kitchen_area")}>
          <Input id="kitchen_area" inputMode="decimal" {...register("kitchen_area")} />
        </Field>
        <Field label={ruApp.listings.floor} htmlFor="floor" error={fieldError("floor")}>
          <Input id="floor" inputMode="numeric" invalid={!!e.floor} {...register("floor")} />
        </Field>
        <Field label={ruApp.listings.totalFloors} htmlFor="total_floors" error={fieldError("total_floors")}>
          <Input id="total_floors" inputMode="numeric" invalid={!!e.total_floors} {...register("total_floors")} />
        </Field>
        <Field label={ruApp.listings.buildingYear} htmlFor="building_year" error={fieldError("building_year")}>
          <Input id="building_year" inputMode="numeric" invalid={!!e.building_year} {...register("building_year")} />
        </Field>
        <Field label={ruApp.listings.buildingType} htmlFor="building_type">
          <Select id="building_type" {...register("building_type")}>
            {Object.entries(ruApp.listings.buildingTypes).map(([code, label]) => (
              <option key={code} value={code}>{label}</option>
            ))}
          </Select>
        </Field>
        <Field label={ruApp.listings.condition} htmlFor="condition">
          <Select id="condition" {...register("condition")}>
            {Object.entries(ruApp.listings.conditions).map(([code, label]) => (
              <option key={code} value={code}>{label}</option>
            ))}
          </Select>
        </Field>
      </Section>

      <div className="flex justify-end">
        <Button type="submit" loading={create.isPending}>{ruApp.listings.create}</Button>
      </div>
    </form>
  );
}

/** Edit form: price, description, and contacts. Property characteristics are not editable here. */
export function EditListingForm({ listing }: { listing: ListingDetail }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const form = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    defaultValues: {
      price: listing.price,
      currency: listing.currency as "KZT" | "USD",
      description: listing.description,
      contact_person: listing.contact_person,
      contact_phone: listing.contact_phone,
    },
  });
  const { register, handleSubmit, formState } = form;
  const e = formState.errors;

  const save = useMutation({
    mutationFn: (v: EditValues) =>
      api(`listings/${listing.id}/`, {
        method: "PATCH",
        json: { ...v, price: num(v.price), description: v.description ?? "" },
      }),
    onSuccess: () => {
      toast.success(ruApp.listings.saved);
      queryClient.invalidateQueries({ queryKey: ["listing-edit", listing.id] });
    },
    onError: (error) => toast.error(errorText(error)),
  });

  return (
    <form onSubmit={handleSubmit((v) => save.mutate(v))} noValidate className="space-y-6 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <p className="rounded-lg bg-graphite-100 px-3 py-2 text-sm text-graphite-600">{ruApp.listings.editLimited}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={ruApp.listings.price} htmlFor="e-price" error={e.price?.message}>
          <Input id="e-price" inputMode="numeric" invalid={!!e.price} {...register("price")} />
        </Field>
        <Field label={ruApp.listings.currency} htmlFor="e-currency">
          <Select id="e-currency" {...register("currency")}>
            <option value="KZT">{ruApp.listings.currencyKzt}</option>
            <option value="USD">{ruApp.listings.currencyUsd}</option>
          </Select>
        </Field>
        <Field label={ruApp.listings.contactPerson} htmlFor="e-person" error={e.contact_person?.message}>
          <Input id="e-person" invalid={!!e.contact_person} {...register("contact_person")} />
        </Field>
        <Field label={ruApp.listings.contactPhone} htmlFor="e-phone" error={e.contact_phone?.message}>
          <Input id="e-phone" invalid={!!e.contact_phone} {...register("contact_phone")} />
        </Field>
      </div>
      <Field label={ruApp.listings.description} htmlFor="e-desc" error={e.description?.message}>
        <Textarea id="e-desc" rows={6} invalid={!!e.description} {...register("description")} />
      </Field>
      <div className="flex justify-end">
        <Button type="submit" loading={save.isPending}>{ru.common.save}</Button>
      </div>
    </form>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-4 rounded-xl border border-graphite-200 bg-white p-6 shadow-card">
      <h2 className="text-base font-semibold text-graphite-900">{title}</h2>
      <div className="grid gap-4 sm:grid-cols-2">{children}</div>
    </section>
  );
}
