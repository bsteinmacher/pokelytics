import { Suspense } from "react";
import { OpponentsPage } from "@/components/stats/stats-table";

export default function Page() {
  return (
    <Suspense>
      <OpponentsPage />
    </Suspense>
  );
}
