"use client";

import { ruApp } from "@/i18n/ru-app";
import { CreateListingForm } from "../listing-form";

export default function NewListingPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight text-graphite-900">{ruApp.listings.newTitle}</h1>
      <CreateListingForm />
    </div>
  );
}
