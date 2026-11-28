import { Suspense } from "react";
import { MatchupsPage } from "@/components/stats/stats-table";

export default function Page() {
  return (
    <Suspense>
      <MatchupsPage />
    </Suspense>
  );
}
