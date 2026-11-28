import { Suspense } from "react";
import { PrereleasePage } from "@/components/prerelease/prerelease-page";

export default function Page() {
  return (
    <Suspense>
      <PrereleasePage />
    </Suspense>
  );
}
