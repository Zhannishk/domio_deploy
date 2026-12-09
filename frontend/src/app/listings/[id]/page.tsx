import { ListingClient } from "./listing-client";

export default async function ListingPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main className="mx-auto max-w-6xl px-4 py-10 md:px-8">
      <ListingClient id={id} />
    </main>
  );
}
