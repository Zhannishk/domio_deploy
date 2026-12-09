import { LoginForm } from "@/components/auth/auth-forms";
import { ru } from "@/i18n/ru";

export const metadata = { title: ru.auth.loginTitle };

export default function LoginPage() {
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-16">
      <div className="w-full max-w-sm">
        <h1 className="mb-8 text-2xl font-semibold tracking-tight text-graphite-900">{ru.auth.loginTitle}</h1>
        <LoginForm />
      </div>
    </main>
  );
}
