"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { AddMatchDialog } from "@/components/history/add-match-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api, type Match, type Run, type Summary } from "@/lib/api";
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
  const grouped = mode === "prerelease" || mode === "all";
  const runs = useQuery({
    queryKey: ["runs", setCode],
    queryFn: () => api.runs(setCode),
    enabled: ready && grouped,
  });

  const label = (slug: string | null) => deckLabel(slug, names, common("unknown"));
  const setName = (code: string | null) => sets.find((item) => item.code === code)?.name ?? code;

  if (!ready || summary.isLoading || matches.isLoading || (grouped && runs.isLoading)) {
    return <p className="text-sm text-muted-foreground">{common("loading")}</p>;
  }

  const stats = summary.data;
  const listed = matches.data ?? [];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-heading text-xl font-medium">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">
            {stats && stats.games > 0 ? t("recent", { count: stats.games }) : t("empty")}
          </p>
        </div>
        <AddMatchDialog defaultSet={setCode} defaultMode={mode} />
      </div>
      {!stats || stats.games === 0 ? null : (
        <SummaryStrip stats={stats} label={label} query={query} />
      )}
      {mode === "prerelease" ? (
        <RunList
          runs={runs.data ?? []}
          loose={listed.filter((match) => match.run_id == null)}
          label={label}
          setName={setName}
          query={query}
          locale={locale}
        />
      ) : (
        <MatchTimeline
          matches={listed}
          runs={mode === "all" ? (runs.data ?? []) : []}
          label={label}
          setName={setName}
          query={query}
          locale={locale}
        />
      )}
    </div>
  );
}

function matchSet(match: Match) {
  if (match.mode === "prerelease") return match.prerelease_set || match.detected_set;
  return match.set_code;
}

function SummaryStrip({
  stats,
  label,
  query,
}: {
  stats: Summary;
  label: (slug: string | null) => string;
  query: string;
}) {
  const t = useTranslations("history");
  const wins = stats.games === 0 ? 0 : (stats.wins / stats.games) * 100;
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
      {stats.top_decks.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-3">
          {stats.top_decks.map((item) => (
            <Card key={item.deck} size="sm">
              <CardHeader>
                <CardDescription>{t("topDecks")}</CardDescription>
                <CardTitle>{label(item.deck)}</CardTitle>
                <p className="text-sm tabular-nums text-muted-foreground">
                  {record(item.win_rate, item.wins, item.losses)}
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
                <span className={item.result === "win" ? "size-3 rounded-full bg-win" : "size-3 rounded-full bg-loss"} />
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

function MatchTimeline({
  matches,
  runs,
  label,
  setName,
  query,
  locale,
}: {
  matches: Match[];
  runs: Run[];
  label: (slug: string | null) => string;
  setName: (code: string | null) => string | null;
  query: string;
  locale: string;
}) {
  const byRun = new Map(runs.map((run) => [run.id, run]));
  const seen = new Set<number>();
  const items = [];
  for (const match of matches) {
    const run = match.run_id ? byRun.get(match.run_id) : undefined;
    if (run) {
      if (seen.has(run.id)) continue;
      seen.add(run.id);
      items.push(
        <RunCard
          key={`run-${run.id}`}
          run={run}
          label={label}
          setName={setName(run.set_code)}
          query={query}
          locale={locale}
        />,
      );
    } else {
      items.push(
        <MatchRow
          key={match.id}
          match={match}
          href={hrefWithQuery(`/matches/${match.id}`, query)}
          yourDeck={label(match.player_deck)}
          oppDeck={label(match.opponent_deck)}
          setLabel={setName(matchSet(match))}
          locale={locale}
        />,
      );
    }
  }
  return <div className="flex flex-col gap-4">{items}</div>;
}

function RunList({
  runs,
  loose,
  label,
  setName,
  query,
  locale,
}: {
  runs: Run[];
  loose: Match[];
  label: (slug: string | null) => string;
  setName: (code: string | null) => string | null;
  query: string;
  locale: string;
}) {
  const t = useTranslations("history");
  const closed = runs.filter((run) => run.games >= 5);
  const scores = ["5-0", "4-1", "3-2", "2-3", "1-4", "0-5"];
  const counts = new Map(scores.map((score) => [score, 0]));
  for (const run of closed) {
    const score = `${run.wins}-${run.losses}`;
    counts.set(score, (counts.get(score) ?? 0) + 1);
  }
  const average = closed.length
    ? (closed.reduce((sum, run) => sum + run.wins, 0) / closed.length).toFixed(1)
    : null;

  if (runs.length === 0 && loose.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("noRuns")}</p>;
  }

  return (
    <div className="flex flex-col gap-4">
      {closed.length > 0 ? (
        <p className="text-sm text-muted-foreground">
          <span className="text-foreground">{t("distribution")}</span>
          {" · "}
          {scores.map((score) => `${score} ${counts.get(score) ?? 0}`).join(" · ")}
          {" · "}
          {t("average")} {average}
        </p>
      ) : null}
      {runs.map((run) => (
        <RunCard
          key={run.id}
          run={run}
          label={label}
          setName={setName(run.set_code)}
          query={query}
          locale={locale}
        />
      ))}
      {loose.length > 0 ? (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-medium">{t("unassigned")}</h2>
          {loose.map((match) => (
            <MatchRow
              key={match.id}
              match={match}
              href={hrefWithQuery(`/matches/${match.id}`, query)}
              yourDeck={label(match.player_deck)}
              oppDeck={label(match.opponent_deck)}
              setLabel={setName(matchSet(match))}
              locale={locale}
            />
          ))}
        </section>
      ) : null}
    </div>
  );
}

function RunCard({
  run,
  label,
  setName,
  query,
  locale,
}: {
  run: Run;
  label: (slug: string | null) => string;
  setName: string | null;
  query: string;
  locale: string;
}) {
  const t = useTranslations("history");
  const client = useQueryClient();
  const decks = useQuery({
    queryKey: ["prerelease", run.set_code],
    queryFn: () => api.prereleaseDecks(run.set_code),
  });
  const names = (decks.data?.decks ?? []).filter((item) => item.name).map((item) => item.name);
  const options = names.includes(run.deck_name) || !run.deck_name ? names : [run.deck_name, ...names];
  const changeDeck = useMutation({
    mutationFn: (deckName: string) => api.updateRun(run.id, deckName),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["runs"] });
      void client.invalidateQueries({ queryKey: ["matches"] });
      void client.invalidateQueries({ queryKey: ["decks"] });
      void client.invalidateQueries({ queryKey: ["summary"] });
    },
    onError: () => toast.error(t("addFailed")),
  });
  const markers = Array.from({ length: 5 }, (_, index) => run.matches[index]?.result ?? "empty");

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle>
            {run.deck_name || t("emptyRun")}
            <span className="ml-2 tabular-nums">{run.wins}-{run.losses}</span>
          </CardTitle>
          {setName ? <Badge variant="outline">{setName}</Badge> : null}
        </div>
        <div className="flex items-center gap-2">
          {markers.map((marker, index) => (
            <span
              key={index}
              className={
                marker === "win"
                  ? "size-3 rounded-full bg-win"
                  : marker === "loss"
                    ? "size-3 rounded-full bg-loss"
                    : "size-3 rounded-full ring-1 ring-foreground/20"
              }
            />
          ))}
          {options.length > 0 ? (
            <Select
              value={run.deck_name || "none"}
              onValueChange={(value) => {
                if (value && value !== "none" && value !== run.deck_name) changeDeck.mutate(value);
              }}
            >
              <SelectTrigger className="min-w-36">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {run.deck_name ? null : (
                  <SelectItem value="none">{t("emptyRun")}</SelectItem>
                )}
                {options.map((name) => (
                  <SelectItem key={name} value={name}>
                    {name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {run.matches.map((match) => (
          <MatchRow
            key={match.id}
            match={match}
            href={hrefWithQuery(`/matches/${match.id}`, query)}
            yourDeck={label(match.player_deck)}
            oppDeck={label(match.opponent_deck)}
            setLabel={setName}
            locale={locale}
          />
        ))}
      </CardContent>
    </Card>
  );
}

function ManualFacts({ match }: { match: Match }) {
  const history = useTranslations("history");
  const common = useTranslations("common");
  const parts = [
    match.coin_call ? history(match.coin_call) : null,
    match.won_coin == null ? null : history(match.won_coin ? "gotIt" : "missedIt"),
    match.went_first == null
      ? null
      : common(match.went_first ? "turnOrder.first" : "turnOrder.second"),
  ].filter(Boolean);
  if (parts.length === 0) return null;
  return <div className="text-sm text-muted-foreground">{parts.join(" · ")}</div>;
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
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: () => api.deleteMatch(match.id),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["matches"] });
      void client.invalidateQueries({ queryKey: ["runs"] });
      void client.invalidateQueries({ queryKey: ["summary"] });
      toast.success(history("deleted"));
    },
    onError: () => toast.error(history("deleteFailed")),
  });
  const [when, setWhen] = useState(match.played_at.replace("T", " ").slice(0, 16));
  useEffect(() => {
    setWhen(relativeTime(match.played_at, locale));
  }, [match.played_at, locale]);
  const reason = isReason(match.reason) ? common(`reason.${match.reason}`) : match.reason;

  const you = match.brief?.player;
  const them = match.brief?.opponent;
  const center =
    you?.knockouts != null && you.damage != null
      ? `${history("knockouts", { count: you.knockouts })} · ${history("damageDealt", { count: you.damage })}`
      : null;
  const seals = [
    match.went_first ? history("wentFirstBadge") : null,
    match.won_coin ? history("wonCoinBadge") : null,
    match.result === "win" && them?.prizes === 0 ? history("shutout") : null,
    match.result === "win" && match.turns > 0 && match.turns <= 4 ? history("quickWin") : null,
    match.result === "win" && match.reason === "concede" ? history("conceded") : null,
    match.player_mulligans > 0 ? history("mulliganCount", { count: match.player_mulligans }) : null,
  ].filter((item): item is string => Boolean(item));

  return (
    <div className="flex items-stretch gap-2">
    <Link href={href} className="flex min-w-0 flex-1 overflow-hidden rounded-xl bg-card ring-1 ring-foreground/10">
      <div className={match.result === "win" ? "w-1.5 shrink-0 bg-win" : "w-1.5 shrink-0 bg-loss"} />
      <div className="flex min-w-0 flex-1 flex-col gap-3 px-4 py-3">
        <div className="grid gap-3 sm:grid-cols-[11rem_minmax(0,1fr)_auto] sm:items-center">
          <div>
            <div className={match.result === "win" ? "font-medium text-win" : "font-medium text-loss"}>
              {common(`result.${match.result}`)}
            </div>
            <div className="text-xs text-muted-foreground">
              {common(`modes.${match.mode as "ranked" | "prerelease" | "casual"}`)}
              {" · "}
              {when}
            </div>
            <div className="text-xs text-muted-foreground">
              {[match.turns ? history("turnCount", { count: match.turns }) : null, reason].filter(Boolean).join(" · ")}
            </div>
            <div className="mt-2 flex flex-wrap gap-1">
              {setLabel ? <Badge variant="outline">{setLabel}</Badge> : null}
              {match.manual ? <Badge variant="outline">{history("noLog")}</Badge> : null}
            </div>
          </div>
          <div className="min-w-0">
            <div className="truncate text-lg font-medium">{yourDeck}</div>
            {center ? <div className="text-sm text-muted-foreground">{center}</div> : <ManualFacts match={match} />}
          </div>
          <div className="text-sm sm:text-right">
            <div>{[you?.name || common("you"), yourDeck, you?.prizes != null ? history("prizeCount", { count: you.prizes }) : null].filter(Boolean).join(" · ")}</div>
            <div className="text-muted-foreground">
              {[them?.name || match.opponent, oppDeck, them?.prizes != null ? history("prizeCount", { count: them.prizes }) : null].filter(Boolean).join(" · ")}
            </div>
          </div>
        </div>
        {seals.length > 0 ? (
          <div className="flex flex-wrap gap-1">
            {seals.map((seal) => (
              <Badge key={seal} variant="secondary">
                {seal}
              </Badge>
            ))}
          </div>
        ) : null}
      </div>
    </Link>
    {match.manual ? (
      <Button
        variant="outline"
        disabled={remove.isPending}
        onClick={() => {
          if (window.confirm(history("deleteConfirm"))) remove.mutate();
        }}
      >
        {history("delete")}
      </Button>
    ) : null}
    </div>
  );
}
