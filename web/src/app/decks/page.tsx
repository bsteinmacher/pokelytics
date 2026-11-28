import { Suspense } from "react";
import { DecksPage } from "@/components/stats/stats-table";

export default function Page() {
  return (
    <Suspense>
      <DecksPage />
    </Suspense>
  );
}
