import { Suspense } from "react";
import { MatchDetail } from "@/components/match/match-detail";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <Suspense>
      <MatchDetail id={Number(id)} />
    </Suspense>
  );
}
