import { RegisterForm } from "@/components/auth/auth-forms";
import { ru } from "@/i18n/ru";

export const metadata = { title: ru.auth.registerTitle };

export default function RegisterPage() {
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-16">
      <div className="w-full max-w-sm">
        <h1 className="mb-8 text-2xl font-semibold tracking-tight text-graphite-900">{ru.auth.registerTitle}</h1>
        <RegisterForm />
      </div>
    </main>
  );
}
