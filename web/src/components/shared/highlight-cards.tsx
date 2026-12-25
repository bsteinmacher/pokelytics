"use client";

import { ArtWash } from "@/components/art/deck-art";
import { COMPACT_HIGHLIGHT_CARD } from "@/components/shared/rank-card";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DeckStat } from "@/lib/api";
import { record } from "@/lib/format";

type Streak = { result: "win" | "loss" | null; count: number };

/** Compact streak card matching history highlight cards. */
export function StreakHighlightCard({
  title,
  streak,
  winLabel,
  lossLabel,
  empty,
}: {
  title: string;
  streak: Streak;
  winLabel: (count: number) => string;
  lossLabel: (count: number) => string;
  empty: string;
}) {
  const value =
    streak.result == null ? empty : streak.result === "win" ? winLabel(streak.count) : lossLabel(streak.count);

  return (
    <Card size="sm" className={`h-full ${COMPACT_HIGHLIGHT_CARD}`}>
      <CardHeader>
        <CardDescription>{title}</CardDescription>
        {streak.result == null ? (
          <p className="text-sm text-muted-foreground">{empty}</p>
        ) : (
          <CardTitle>{value}</CardTitle>
        )}
      </CardHeader>
    </Card>
  );
}

/** Compact deck highlight with art wash, used on history and home. */
export function DeckHighlightCard({
  title,
  deck,
  label,
  empty,
}: {
  title: string;
  deck: DeckStat | null;
  label: (slug: string | null) => string;
  empty?: string;
}) {
  return (
    <Card size="sm" className={`relative h-full ${COMPACT_HIGHLIGHT_CARD}`}>
      {deck ? <ArtWash artKey={deck.deck} /> : null}
      <CardHeader className="relative">
        <CardDescription>{title}</CardDescription>
        {deck ? (
          <>
            <CardTitle>{label(deck.deck)}</CardTitle>
            <p className="text-sm tabular-nums text-muted-foreground">
              {record(deck.win_rate, deck.wins, deck.losses)}
            </p>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">{empty}</p>
        )}
      </CardHeader>
    </Card>
  );
}
