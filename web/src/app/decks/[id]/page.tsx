import { Suspense } from "react";
import { DeckDetail } from "@/components/decks/deck-detail";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <Suspense>
      <DeckDetail id={Number(id)} />
    </Suspense>
  );
}
