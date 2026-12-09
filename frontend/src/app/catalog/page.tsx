import { CatalogClient } from "./catalog-client";
import { ru } from "@/i18n/ru";

export const metadata = { title: ru.catalog.title };

export default function CatalogPage() {
  return (
    <main className="mx-auto max-w-7xl px-4 py-10 md:px-8">
      <CatalogClient />
    </main>
  );
}
