"use client";

import Link from "next/link";
import { TriangleAlert } from "lucide-react";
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
import { api, type Match, type Run } from "@/lib/api";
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
  const runs = useQuery({
    queryKey: ["runs", setCode],
    queryFn: () => api.runs(setCode),
    enabled: ready && mode === "prerelease",
  });

  const label = (slug: string | null) => deckLabel(slug, names, common("unknown"));
  const setName = (code: string | null) => sets.find((item) => item.code === code)?.name ?? code;

  if (!ready || summary.isLoading || matches.isLoading || (mode === "prerelease" && runs.isLoading)) {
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
      <>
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
      </>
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
        <div className="flex flex-col gap-2">
          {listed.map((match) => (
            <MatchRow
              key={match.id}
              match={match}
              href={hrefWithQuery(`/matches/${match.id}`, query)}
              yourDeck={label(match.player_deck)}
              oppDeck={label(match.opponent_deck)}
              setLabel={null}
              locale={locale}
            />
          ))}
        </div>
      )}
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
              setLabel={setName(match.prerelease_set || match.detected_set)}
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
        <div>
          <CardTitle>
            {run.deck_name || t("emptyRun")}
            <span className="ml-2 tabular-nums">{run.wins}-{run.losses}</span>
          </CardTitle>
          <CardDescription>{setName}</CardDescription>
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
            setLabel={null}
            locale={locale}
          />
        ))}
      </CardContent>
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

  return (
    <div className="flex items-stretch gap-2">
    <Link href={href} className="flex min-w-0 flex-1 overflow-hidden rounded-xl bg-card ring-1 ring-foreground/10">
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
        {match.manual ? null : (
        <div className="text-sm text-muted-foreground">
          {match.went_first ? common("turnOrder.first") : common("turnOrder.second")}
          {" · "}
          {history("prizes")} {match.player_prizes}/{match.opponent_prizes}
          {" · "}
          {history("mulligans")} {match.player_mulligans}/{match.opponent_mulligans}
          {" · "}
          {history("turns")} {match.turns}
        </div>
        )}
        <Badge variant="secondary">
          {common(`modes.${match.mode as "ranked" | "prerelease" | "casual"}`)}
        </Badge>
        {match.manual ? <Badge variant="outline">{history("noLog")}</Badge> : null}
        {setLabel ? <span className="text-sm text-muted-foreground">{setLabel}</span> : null}
        {match.client_errors > 0 ? (
          <TriangleAlert className="size-4 text-destructive" aria-label={history("clientErrors")} />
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
