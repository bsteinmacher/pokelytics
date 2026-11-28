"use client";

import Link from "next/link";
import { TriangleAlert } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Match } from "@/lib/api";
import { deckLabel, isReason, record, relativeTime } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

export function HistoryPage() {
  const t = useTranslations("history");
  const common = useTranslations("common");
  const locale = useLocale();
  const { setCode, mode, ready, query, sets } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const summary = useQuery({
    queryKey: ["summary", setCode, mode, 20],
    queryFn: () => api.summary(setCode, mode, 20),
    enabled: ready,
  });
  const matches = useQuery({
    queryKey: ["matches", setCode, mode],
    queryFn: () => api.matches(setCode, mode),
    enabled: ready,
  });

  const label = (slug: string | null) => deckLabel(slug, names, common("unknown"));
  const setName = (code: string | null) => sets.find((item) => item.code === code)?.name ?? code;

  if (!ready || summary.isLoading || matches.isLoading) {
    return <p className="text-sm text-muted-foreground">{common("loading")}</p>;
  }

  const stats = summary.data;
  if (!stats || stats.games === 0) {
    return <p className="text-sm text-muted-foreground">{t("empty")}</p>;
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="font-heading text-xl font-medium">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("recent", { count: stats.games })}</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label={common("winRate")} value={record(stats.win_rate, stats.wins, stats.losses)} />
        <Stat
          label={t("wentFirst")}
          value={record(stats.went_first_win_rate, stats.went_first_wins, stats.went_first_losses)}
        />
        <Stat
          label={t("wentSecond")}
          value={record(stats.went_second_win_rate, stats.went_second_wins, stats.went_second_losses)}
        />
        <Stat
          label={t("streak")}
          value={
            stats.streak.result
              ? t("streakValue", {
                  count: stats.streak.count,
                  result: common(`result.${stats.streak.result}`),
                })
              : "—"
          }
        />
      </div>
      {stats.top_decks.length > 0 ? (
        <p className="text-sm text-muted-foreground">
          <span className="text-foreground">{t("topDecks")}</span>
          {" · "}
          {stats.top_decks
            .map((item) => `${label(item.deck)} ${record(item.win_rate, item.wins, item.losses)}`)
            .join(" · ")}
        </p>
      ) : null}
      <div className="flex flex-col gap-2">
        {(matches.data ?? []).map((match) => (
          <MatchRow
            key={match.id}
            match={match}
            href={hrefWithQuery(`/matches/${match.id}`, query)}
            yourDeck={label(match.player_deck)}
            oppDeck={label(match.opponent_deck)}
            setLabel={
              match.mode === "prerelease"
                ? setName(match.prerelease_set || match.detected_set)
                : null
            }
            locale={locale}
          />
        ))}
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardDescription>{label}</CardDescription>
        <CardTitle className="tabular-nums">{value}</CardTitle>
      </CardHeader>
    </Card>
  );
}

function MatchRow({
  match,
  href,
  yourDeck,
  oppDeck,
  setLabel,
  locale,
}: {
  match: Match;
  href: string;
  yourDeck: string;
  oppDeck: string;
  setLabel: string | null;
  locale: string;
}) {
  const common = useTranslations("common");
  const history = useTranslations("history");
  const [when, setWhen] = useState(match.played_at.replace("T", " ").slice(0, 16));
  useEffect(() => {
    setWhen(relativeTime(match.played_at, locale));
  }, [match.played_at, locale]);
  const reason = isReason(match.reason) ? common(`reason.${match.reason}`) : match.reason;

  return (
    <Link href={href} className="flex overflow-hidden rounded-xl bg-card ring-1 ring-foreground/10">
      <div className={match.result === "win" ? "w-1.5 shrink-0 bg-win" : "w-1.5 shrink-0 bg-loss"} />
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-6 gap-y-1 px-4 py-3">
        <div className="w-40">
          <div className={match.result === "win" ? "font-medium text-win" : "font-medium text-loss"}>
            {common(`result.${match.result}`)}
            <span className="font-normal text-muted-foreground"> · {reason}</span>
          </div>
          <div className="text-xs text-muted-foreground">{when}</div>
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate">
            {yourDeck}
            <span className="text-muted-foreground"> {common("vs")} </span>
            {oppDeck}
          </div>
          <div className="truncate text-sm text-muted-foreground">{match.opponent}</div>
        </div>
        <div className="text-sm text-muted-foreground">
          {match.went_first ? common("turnOrder.first") : common("turnOrder.second")}
          {" · "}
          {history("prizes")} {match.player_prizes}/{match.opponent_prizes}
          {" · "}
          {history("mulligans")} {match.player_mulligans}/{match.opponent_mulligans}
          {" · "}
          {history("turns")} {match.turns}
        </div>
        <Badge variant="secondary">
          {common(`modes.${match.mode as "ranked" | "prerelease" | "casual"}`)}
        </Badge>
        {setLabel ? <span className="text-sm text-muted-foreground">{setLabel}</span> : null}
        {match.client_errors > 0 ? (
          <TriangleAlert className="size-4 text-destructive" aria-label={history("clientErrors")} />
        ) : null}
      </div>
    </Link>
  );
}
