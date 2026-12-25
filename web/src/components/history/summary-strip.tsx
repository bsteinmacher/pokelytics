"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { ArtWash } from "@/components/art/deck-art";
import { COMPACT_HIGHLIGHT_CARD, RankCard } from "@/components/shared/rank-card";
import { ResultDot } from "@/components/shared/result-elements";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { RankEntry, Summary } from "@/lib/api";
import { record } from "@/lib/format";
import { hrefWithQuery } from "@/lib/filters";

/** Summary win-rate bar, turn-order/prize averages, deck highlights, and recent match dots. */
export function SummaryStrip({
  stats,
  label,
  query,
  mode,
  rankHistory,
}: {
  stats: Summary;
  label: (slug: string | null) => string;
  query: string;
  mode: string;
  rankHistory?: RankEntry[];
}) {
  const t = useTranslations("history");
  const wins = stats.games === 0 ? 0 : (stats.wins / stats.games) * 100;
  const ranked = mode === "ranked";
  const highlights = (
    [
      { key: "mostPlayed", deck: stats.most_played },
      { key: "bestWinRate", deck: stats.best_deck },
      { key: "worstWinRate", deck: stats.worst_deck },
      { key: "mostFaced", deck: stats.most_faced },
    ] as const
  ).flatMap((item) => {
    if (ranked && item.key === "mostFaced") return [];
    return item.deck == null ? [] : [{ key: item.key, deck: item.deck }];
  });
  const showRank = ranked && rankHistory != null;
  const rank = showRank ? (rankHistory.at(-1) ?? null) : null;

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex h-2 min-w-48 flex-1 overflow-hidden rounded-full bg-muted">
          <div className="bg-win" style={{ width: `${wins}%` }} />
          <div className="bg-loss" style={{ width: `${100 - wins}%` }} />
        </div>
        <span className="font-medium tabular-nums">{record(stats.win_rate, stats.wins, stats.losses)}</span>
      </div>
      <p className="text-sm text-muted-foreground">
        {t("wentFirst")} {record(stats.went_first_win_rate, stats.went_first_wins, stats.went_first_losses)}
        {" · "}
        {t("wentSecond")} {record(stats.went_second_win_rate, stats.went_second_wins, stats.went_second_losses)}
      </p>
      <p className="text-sm">
        <span className="text-muted-foreground">{t("avgPrizes")}</span>
        {" · "}
        <span className="tabular-nums">{stats.avg_prizes_taken ?? "—"}</span> {t("taken")}
        {" · "}
        <span className="tabular-nums">{stats.avg_prizes_given ?? "—"}</span> {t("given")}
      </p>
      {showRank || highlights.length > 0 ? (
        <div className="grid auto-rows-fr gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {showRank && rankHistory ? <RankCard rank={rank} history={rankHistory} size="sm" /> : null}
          {highlights.map((item) => (
            <Card key={item.key} size="sm" className={`relative h-full ${COMPACT_HIGHLIGHT_CARD}`}>
              <ArtWash artKey={item.deck.deck} />
              <CardHeader className="relative">
                <CardDescription>{t(item.key)}</CardDescription>
                <CardTitle>{label(item.deck.deck)}</CardTitle>
                <p className="text-sm tabular-nums text-muted-foreground">
                  {record(item.deck.win_rate, item.deck.wins, item.deck.losses)}
                </p>
              </CardHeader>
            </Card>
          ))}
        </div>
      ) : null}
      {stats.recent.length > 0 ? (
        <div className="flex flex-col gap-2">
          <p className="text-sm text-muted-foreground">{t("lastMatches")}</p>
          <div className="flex flex-wrap gap-3">
            {stats.recent.map((item) => (
              <Link
                key={item.id}
                href={hrefWithQuery(`/matches/${item.id}`, query)}
                title={label(item.opponent_deck)}
                className="flex w-16 flex-col items-center gap-1"
              >
                <ResultDot result={item.result === "win" ? "win" : "loss"} />
                <span className="w-full truncate text-center text-[11px] text-muted-foreground">
                  {label(item.opponent_deck)}
                </span>
              </Link>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
