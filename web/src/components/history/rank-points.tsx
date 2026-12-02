"use client";

import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";

export function RankPoints({
  delta,
  shared,
}: {
  delta: number | null;
  shared: number | null;
}) {
  const history = useTranslations("history");
  if (delta == null) return null;
  const points = `${delta > 0 ? "+" : ""}${delta}`;
  const text = history("rankPoints", { points });
  const note = shared != null && shared > 1 ? history("rankShared", { count: shared }) : null;
  const tone = delta > 0 ? "text-win" : delta < 0 ? "text-loss" : undefined;
  return (
    <Badge variant="secondary" title={note ?? undefined} className={tone}>
      {note ? `${text} · ${note}` : text}
    </Badge>
  );
}
