"use client";

import { useTranslations } from "next-intl";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { RankEntry } from "@/lib/api";
import { LEAGUE_COLOR, LEAGUES, tierLabel, type League } from "@/lib/rank";

/** Shared min height for compact rank and history highlight cards. */
export const COMPACT_HIGHLIGHT_CARD = "min-h-36";

/** Rank points, league badge, and sparkline. Compact size matches history highlight cards. */
export function RankCard({
  rank,
  history,
  size = "default",
}: {
  rank: RankEntry | null;
  history: RankEntry[];
  size?: "default" | "sm";
}) {
  const t = useTranslations("home");
  const league = rank && isLeague(rank.league) ? rank.league : null;
  const color = league ? LEAGUE_COLOR[league] : undefined;
  const compact = size === "sm";

  return (
    <Card size={size} className={`relative h-full min-w-0 ${compact ? COMPACT_HIGHLIGHT_CARD : ""}`}>
      {color ? (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 h-1/2"
          style={{
            backgroundImage: `linear-gradient(to bottom, color-mix(in srgb, ${color} 42%, transparent), transparent)`,
          }}
        />
      ) : null}
      <CardHeader className="relative">
        <CardTitle>{t("rank")}</CardTitle>
        {rank && league ? (
          <>
            <span
              className="inline-flex w-fit items-center gap-1.5 rounded-full px-2 py-0.5 text-xs"
              style={{ backgroundColor: `color-mix(in srgb, ${color} 12%, transparent)` }}
            >
              <span aria-hidden="true" className="size-1.5 rounded-full" style={{ backgroundColor: color }} />
              {t(`leagues.${league}`)}
            </span>
            <p
              className={
                compact
                  ? "font-heading text-xl font-medium tabular-nums"
                  : "font-heading text-3xl font-medium tabular-nums"
              }
            >
              {rank.points != null ? rank.points : tierLabel(rank.tier)}
            </p>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">{t("rankEmpty")}</p>
        )}
      </CardHeader>
      {rank && history.length > 1 ? (
        <CardContent className="relative mt-auto">
          <RankLine history={history} color={color} compact={compact} />
        </CardContent>
      ) : null}
    </Card>
  );
}

function RankLine({
  history,
  color,
  compact,
}: {
  history: RankEntry[];
  color?: string;
  compact?: boolean;
}) {
  const values = history.map((item, index) => item.points ?? index);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(max - min, 1);
  const line = values
    .map((value, index) => {
      const x = values.length === 1 ? 0 : (index / (values.length - 1)) * 100;
      const y = 24 - ((value - min) / span) * 24;
      return `${index === 0 ? "M" : "L"}${x.toFixed(2)},${y.toFixed(2)}`;
    })
    .join(" ");
  return (
    <svg viewBox="0 0 100 24" className={compact ? "h-8 w-full" : "h-10 w-full"} aria-hidden="true">
      <path d={line} fill="none" stroke={color ?? "currentColor"} strokeWidth="1.6" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function isLeague(value: string): value is League {
  return (LEAGUES as readonly string[]).includes(value);
}
