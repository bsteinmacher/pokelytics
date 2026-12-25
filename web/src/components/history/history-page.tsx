"use client";

import { useQuery } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { AddMatchDialog } from "@/components/history/add-match-dialog";
import { MatchRow } from "@/components/history/match-row";
import { RunCard } from "@/components/history/run-card";
import { SummaryStrip } from "@/components/history/summary-strip";
import { api, type Match, type Run } from "@/lib/api";
import { deckLabel } from "@/lib/format";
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
  const ranked = mode === "ranked";
  const runs = useQuery({
    queryKey: ["runs", setCode],
    queryFn: () => api.runs(setCode),
    enabled: ready && grouped,
  });
  const rank = useQuery({
    queryKey: ["rank"],
    queryFn: () => api.rank(),
    enabled: ready && ranked,
  });

  const label = (slug: string | null) => deckLabel(slug, names, common("unknown"));
  const setName = (code: string | null) => sets.find((item) => item.code === code)?.name ?? code;

  if (!ready || summary.isLoading || matches.isLoading || (grouped && runs.isLoading) || (ranked && rank.isLoading)) {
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
        <SummaryStrip
          stats={stats}
          label={label}
          query={query}
          mode={mode}
          rankHistory={ranked ? (rank.data ?? []) : undefined}
        />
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

  if (runs.length === 0 && loose.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("noRuns")}</p>;
  }

  return (
    <div className="flex flex-col gap-4">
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
