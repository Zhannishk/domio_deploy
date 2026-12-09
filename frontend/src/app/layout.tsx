import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";
import { ru } from "@/i18n/ru";
import { ruApp } from "@/i18n/ru-app";

export const metadata: Metadata = {
  title: { default: ru.brand, template: `%s · ${ru.brand}` },
  description: ruApp.shared.metaDescription,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
