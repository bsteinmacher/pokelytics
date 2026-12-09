"use client";

import { ArtImage } from "@/components/art/deck-art";
import type { DeckStat } from "@/lib/api";
import { percent, record } from "@/lib/format";

/** Vertical win-rate bar chart with deck art backgrounds. */
export function DeckBars({
  rows,
  label,
  onPick,
}: {
  rows: (DeckStat & { art: string })[];
  label: (slug: string) => string;
  onPick: (deck: string) => void;
}) {
  return (
    <div className="flex h-64 items-end gap-3">
      {rows.map((row) => {
        const rate = percent(row.win_rate) ?? 0;
        return (
          <button
            key={row.deck}
            type="button"
            className="flex h-full min-w-0 flex-1 flex-col justify-end gap-1"
            onClick={() => onPick(row.deck)}
          >
            <span className="text-center text-[11px] tabular-nums text-muted-foreground">
              {record(row.win_rate, row.wins, row.losses)}
            </span>
            <span
              className={
                row.games < 5
                  ? "relative block w-full overflow-hidden rounded-md bg-muted opacity-45 ring-1 ring-foreground/15"
                  : "relative block w-full overflow-hidden rounded-md bg-muted ring-1 ring-foreground/15 hover:ring-foreground/40"
              }
              style={{ height: `${Math.max(rate, 8)}%` }}
            >
              <ArtImage artKey={row.art} className="absolute inset-0 h-full w-full" />
              <span className="absolute inset-0 bg-gradient-to-b from-transparent via-card/20 to-card" />
            </span>
            <span className="truncate text-center text-xs">{label(row.deck)}</span>
          </button>
        );
      })}
    </div>
  );
}
