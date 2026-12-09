"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";

const loginSchema = z.object({
  email: z.string().min(1, ru.common.requiredField).email(ruApp.shared.emailInvalid),
  password: z.string().min(1, ru.common.requiredField),
});

const registerSchema = z
  .object({
    full_name: z.string().min(2, ruApp.shared.nameRequired).max(150),
    email: z.string().min(1, ru.common.requiredField).email(ruApp.shared.emailInvalid),
    password: z
      .string()
      .min(10, ruApp.shared.passwordMin)
      .regex(/[A-Za-zА-Яа-я]/, ruApp.shared.passwordLetters)
      .regex(/\d|[^A-Za-zА-Яа-я0-9]/, ruApp.shared.passwordDigitOrSymbol),
    wantsSeller: z.boolean(),
    wantsRealtor: z.boolean(),
    professional: z.enum(["", "LAWYER", "APPRAISER", "NOTARY"]),
  });

type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

async function postJson(url: string, body: unknown) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    credentials: "same-origin",
  });
  const data = await response.json().catch(() => ({}));
  return { ok: response.ok, status: response.status, data };
}

export function LoginForm() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" } });

  async function onSubmit(values: LoginValues) {
    setServerError(null);
    const result = await postJson("/api/auth/login", values);
    if (!result.ok) {
      setServerError(result.data?.error?.message ?? ru.auth.invalidCredentials);
      return;
    }
    router.push("/dashboard");
    router.refresh();
  }

  const { register, handleSubmit, formState } = form;
  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
      <Field label={ru.auth.email} htmlFor="email" error={formState.errors.email?.message}>
        <Input id="email" type="email" autoComplete="email" invalid={!!formState.errors.email} {...register("email")} />
      </Field>
      <Field label={ru.auth.password} htmlFor="password" error={formState.errors.password?.message}>
        <Input id="password" type="password" autoComplete="current-password" invalid={!!formState.errors.password} {...register("password")} />
      </Field>
      {serverError ? <p role="alert" className="text-sm text-red-600">{serverError}</p> : null}
      <Button type="submit" className="w-full" loading={formState.isSubmitting}>
        {ru.auth.submitLogin}
      </Button>
      <p className="text-center text-sm text-graphite-400">
        {ru.auth.noAccount}{" "}
        <Link href="/register" className="font-medium text-brand-700 hover:underline">
          {ru.nav.register}
        </Link>
      </p>
    </form>
  );
}

export function RegisterForm() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { full_name: "", email: "", password: "", wantsSeller: false, wantsRealtor: false, professional: "" },
  });

  async function onSubmit(values: RegisterValues) {
    setServerError(null);
    const roles: string[] = [];
    if (values.wantsSeller) roles.push("SELLER");
    if (values.wantsRealtor) roles.push("REALTOR");
    const result = await postJson("/api/auth/register", {
      full_name: values.full_name,
      email: values.email,
      password: values.password,
      roles,
      professional_category: values.professional || null,
    });
    if (!result.ok) {
      const details = result.data?.error?.details;
      setServerError(result.data?.error?.message ?? (details ? ruApp.shared.checkInput : ruApp.shared.registerFailed));
      return;
    }
    // A professional applicant lands on the profile form to complete it for review.
    router.push(values.professional ? "/professional" : "/dashboard");
    router.refresh();
  }

  const { register, handleSubmit, formState } = form;
  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
      <Field label={ru.auth.fullName} htmlFor="full_name" error={formState.errors.full_name?.message}>
        <Input id="full_name" autoComplete="name" invalid={!!formState.errors.full_name} {...register("full_name")} />
      </Field>
      <Field label={ru.auth.email} htmlFor="email" error={formState.errors.email?.message}>
        <Input id="email" type="email" autoComplete="email" invalid={!!formState.errors.email} {...register("email")} />
      </Field>
      <Field label={ru.auth.password} htmlFor="password" error={formState.errors.password?.message} hint={ruApp.shared.passwordHint}>
        <Input id="password" type="password" autoComplete="new-password" invalid={!!formState.errors.password} {...register("password")} />
      </Field>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium text-graphite-800">{ru.auth.roles}</legend>
        <p className="text-xs text-graphite-400">{ru.auth.roleBuyer} — {ruApp.shared.buyerAutoRole}.</p>
        <label className="flex items-center gap-2 text-sm text-graphite-800">
          <input type="checkbox" className="h-4 w-4 accent-brand-600" {...register("wantsSeller")} />
          {ru.auth.roleSeller}
        </label>
        <label className="flex items-center gap-2 text-sm text-graphite-800">
          <input type="checkbox" className="h-4 w-4 accent-brand-600" {...register("wantsRealtor")} />
          {ru.auth.roleRealtor}
        </label>
      </fieldset>
      <Field label={ruApp.shared.professionalLabel} htmlFor="professional" hint={ruApp.shared.professionalHint}>
        <Select id="professional" {...register("professional")}>
          <option value="">{ruApp.shared.professionalNone}</option>
          <option value="LAWYER">{ruApp.shared.professionalLawyer}</option>
          <option value="APPRAISER">{ruApp.shared.professionalAppraiser}</option>
          <option value="NOTARY">{ruApp.shared.professionalNotary}</option>
        </Select>
      </Field>
      {serverError ? <p role="alert" className="text-sm text-red-600">{serverError}</p> : null}
      <Button type="submit" className="w-full" loading={formState.isSubmitting}>
        {ru.auth.submitRegister}
      </Button>
      <p className="text-center text-sm text-graphite-400">
        {ru.auth.haveAccount}{" "}
        <Link href="/login" className="font-medium text-brand-700 hover:underline">
          {ru.nav.login}
        </Link>
      </p>
    </form>
  );
}
