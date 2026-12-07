"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDownIcon, ChevronUpIcon, PencilIcon } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { ArtPicker, ArtWash } from "@/components/art/deck-art";
import { AddMatchDialog } from "@/components/history/add-match-dialog";
import { RankPoints } from "@/components/history/rank-points";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, type Match, type Run, type Summary } from "@/lib/api";
import { deckLabel, endingMessage, isReason, record, relativeTime } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

function named(value: string | null | undefined, fallback: string) {
  const cleaned = (value || "").trim();
  if (!cleaned || cleaned === "unknown") return fallback;
  return cleaned;
}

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
  const highlights = (
    [
      { key: "mostPlayed", deck: stats.most_played },
      { key: "bestWinRate", deck: stats.best_deck },
      { key: "worstWinRate", deck: stats.worst_deck },
      { key: "mostFaced", deck: stats.most_faced },
    ] as const
  ).flatMap((item) => (item.deck == null ? [] : [{ key: item.key, deck: item.deck }]));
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
      {highlights.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {highlights.map((item) => (
            <Card key={item.key} size="sm" className="relative">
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
  const common = useTranslations("common");
  const [open, setOpen] = useState(false);
  const markers = Array.from({ length: 5 }, (_, index) => run.matches[index]?.result ?? "empty");
  const listed = [...run.matches].reverse();
  const Icon = open ? ChevronUpIcon : ChevronDownIcon;
  const finished = run.games >= 5;
  const stripe = !finished ? "bg-foreground/20" : run.wins > run.losses ? "bg-win" : "bg-loss";

  return (
    <Card className="relative flex-row gap-0 overflow-hidden py-0">
      <ArtWash artKey={run.deck_name} />
      <div className={`w-1.5 shrink-0 ${stripe}`} />
      <div className="relative flex min-w-0 flex-1 flex-col gap-4 py-4">
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 py-0">
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle>
            {run.deck_name || t("emptyRun")}
            <span className="ml-2 tabular-nums">{run.wins}-{run.losses}</span>
          </CardTitle>
          <Badge variant="secondary">{common("modes.prerelease")}</Badge>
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
          {open ? <RunDeckButton run={run} /> : null}
          <Button
            variant="ghost"
            size="icon-sm"
            aria-expanded={open}
            aria-label={open ? t("collapse") : t("expand")}
            onClick={() => setOpen((current) => !current)}
          >
            <Icon />
          </Button>
        </div>
      </CardHeader>
      {open ? (
      <CardContent className="flex flex-col gap-2">
        {listed.map((match) => (
          <MatchRow
            key={match.id}
            match={match}
            href={hrefWithQuery(`/matches/${match.id}`, query)}
            yourDeck={label(match.player_deck)}
            oppDeck={label(match.opponent_deck)}
            setLabel={setName}
            locale={locale}
            inRun
          />
        ))}
      </CardContent>
      ) : null}
      </div>
    </Card>
  );
}

function RunDeckButton({ run }: { run: Run }) {
  const t = useTranslations("history");
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [choice, setChoice] = useState("other");
  const [pokemon, setPokemon] = useState("");
  const [artOpen, setArtOpen] = useState(false);
  const decks = useQuery({
    queryKey: ["prerelease", run.set_code],
    queryFn: () => api.prereleaseDecks(run.set_code),
    enabled: open,
  });
  const names = (decks.data?.decks ?? []).map((item) => item.name).filter(Boolean);
  const options = [
    ...names.map((name) => ({ value: name, label: name })),
    ...(choice !== "other" && choice && !names.includes(choice) ? [{ value: choice, label: choice }] : []),
    { value: "other", label: t("otherDeck") },
  ];
  const artName = (choice === "other" ? pokemon : choice).trim();
  const save = useMutation({
    mutationFn: () => api.updateRun(run.id, artName, choice === "other"),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["runs"] });
      void client.invalidateQueries({ queryKey: ["matches"] });
      void client.invalidateQueries({ queryKey: ["decks"] });
      void client.invalidateQueries({ queryKey: ["matchups"] });
      void client.invalidateQueries({ queryKey: ["summary"] });
      toast.success(t("runDeckSaved"));
      setOpen(false);
    },
    onError: () => toast.error(t("runDeckFailed")),
  });

  return (
    <>
      <Button
        variant="secondary"
        size="icon-sm"
        aria-label={t("editRunDeck")}
        onClick={() => {
          setChoice(run.custom ? "other" : run.deck_name || "other");
          setPokemon(run.custom ? run.deck_name : "");
          setOpen(true);
        }}
      >
        <PencilIcon />
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t("editRunDeck")}</DialogTitle>
          </DialogHeader>
          <div className="flex flex-col gap-3">
            <Select
              value={options.some((item) => item.value === choice) ? choice : "other"}
              onValueChange={(value) => {
                if (value) setChoice(value);
              }}
            >
              <SelectTrigger className="w-full">
                <SelectValue>
                  {(selected: string | null) => options.find((item) => item.value === selected)?.label ?? selected}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                {options.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <label className="grid gap-1 text-xs text-muted-foreground">
              {t("mainPokemon")}
              <Input
                value={pokemon}
                disabled={choice !== "other"}
                onChange={(event) => setPokemon(event.target.value)}
              />
            </label>
            <Button variant="outline" className="w-fit" disabled={!artName} onClick={() => setArtOpen(true)}>
              {t("chooseArt")}
            </Button>
          </div>
          <DialogFooter>
            <Button disabled={save.isPending || !artName} onClick={() => save.mutate()}>
              {t("save")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <ArtPicker artKey={artName || null} open={artOpen} onOpenChange={setArtOpen} />
    </>
  );
}

function SideSummary({
  name,
  deck,
  artKey,
  knockouts,
  damage,
  prizes,
  muted = false,
  align = "right",
  extra = null,
}: {
  name: string;
  deck: string;
  artKey: string | null;
  knockouts: number | null | undefined;
  damage: number | null | undefined;
  prizes: number | null;
  muted?: boolean;
  align?: "left" | "right";
  extra?: ReactNode;
}) {
  const history = useTranslations("history");
  const combat =
    knockouts != null && damage != null
      ? `${history("knockouts", { count: knockouts })} · ${history("damageDealt", { count: damage })}`
      : null;
  return (
    <div className={muted ? "relative h-full min-w-0 overflow-hidden text-muted-foreground" : "relative h-full min-w-0 overflow-hidden"}>
      <ArtWash artKey={artKey} align={align} bottom />
      <div className={align === "left" ? "relative ml-[42%] text-right" : "relative"}>
      <div className={muted ? "truncate font-medium" : "truncate font-medium text-foreground"}>
        {[name, deck].filter(Boolean).join(" · ")}
      </div>
      {combat ? <div className="text-sm text-muted-foreground">{combat}</div> : extra}
      {prizes != null ? (
        <div className="text-sm text-muted-foreground">{history("prizeCount", { count: prizes })}</div>
      ) : null}
      </div>
    </div>
  );
}

function ManualFacts({ match }: { match: Match }) {
  const history = useTranslations("history");
  const common = useTranslations("common");
  const choice = match.coin_choice;
  const caller = choice
    ? choice.side === "player"
      ? common("you")
      : named(match.opponent, history("opponent"))
    : null;
  const parts = [
    caller && choice ? `${caller} · ${history(choice.call)}` : null,
    match.won_coin == null ? null : history(match.won_coin ? "wonCoinBadge" : "lostCoinBadge"),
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
  inRun = false,
}: {
  match: Match;
  href: string;
  yourDeck: string;
  oppDeck: string;
  setLabel: string | null;
  locale: string;
  inRun?: boolean;
}) {
  const common = useTranslations("common");
  const history = useTranslations("history");
  const [when, setWhen] = useState(match.played_at.replace("T", " ").slice(0, 16));
  useEffect(() => {
    setWhen(relativeTime(match.played_at, locale));
  }, [match.played_at, locale]);
  const you = match.brief?.player;
  const them = match.brief?.opponent;
  const sided = endingMessage(match.reason, match.result);
  const ending = sided
    ? history(sided)
    : isReason(match.reason)
      ? common(`reason.${match.reason}`)
      : match.reason;
  const choice = match.coin_choice;
  const caller = choice
    ? choice.side === "player"
      ? common("you")
      : named(them?.name || match.opponent, history("opponent"))
    : null;
  const seals = [
    caller && choice ? `${caller} · ${history(choice.call)}` : null,
    match.won_coin == null ? null : history(match.won_coin ? "wonCoinBadge" : "lostCoinBadge"),
    match.went_first == null ? null : history(match.went_first ? "wentFirstBadge" : "wentSecondBadge"),
    match.player_mulligans > 0 ? history("mulliganCount", { count: match.player_mulligans }) : null,
    ending || null,
  ].filter((item): item is string => Boolean(item));

  return (
    <Link href={href} className="relative flex min-w-0 overflow-hidden rounded-xl bg-card ring-1 ring-foreground/10">
      <div className={match.result === "win" ? "relative w-1.5 shrink-0 bg-win" : "relative w-1.5 shrink-0 bg-loss"} />
      <div className="relative flex min-w-0 flex-1 flex-col gap-3 px-4 py-3">
        <div className="grid gap-3 sm:grid-cols-[11rem_minmax(0,1fr)_minmax(0,1fr)] sm:items-stretch">
          <div>
            <div className={match.result === "win" ? "font-medium text-win" : "font-medium text-loss"}>
              {common(`result.${match.result}`)}
            </div>
            <div className="text-xs text-muted-foreground">{when}</div>
            {match.turns ? (
              <div className="text-xs text-muted-foreground">{history("turnCount", { count: match.turns })}</div>
            ) : null}
            {!inRun || match.manual ? (
              <div className="mt-2 flex flex-wrap gap-1">
                {inRun ? null : (
                  <Badge variant="secondary">
                    {common(`modes.${match.mode as "ranked" | "prerelease" | "casual"}`)}
                  </Badge>
                )}
                <RankPoints delta={match.rank_delta} shared={match.rank_shared} />
                {!inRun && setLabel ? <Badge variant="outline">{setLabel}</Badge> : null}
                {match.manual ? <Badge variant="outline">{history("noLog")}</Badge> : null}
              </div>
            ) : null}
          </div>
          <SideSummary
            name={you?.name || common("you")}
            deck={yourDeck}
            artKey={match.player_deck}
            knockouts={you?.knockouts}
            damage={you?.damage}
            prizes={you?.prizes ?? match.player_prizes}
            extra={<ManualFacts match={match} />}
          />
          <SideSummary
            name={them?.name || match.opponent || history("opponent")}
            deck={oppDeck}
            artKey={match.opponent_deck}
            knockouts={them?.knockouts}
            damage={them?.damage}
            prizes={them?.prizes ?? match.opponent_prizes}
            muted
            align="left"
          />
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
  );
}
