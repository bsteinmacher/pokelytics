"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ArtWash } from "@/components/art/deck-art";
import { RankPoints } from "@/components/history/rank-points";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type Archetype, type Match } from "@/lib/api";
import { deckLabel, ENDINGS, endingMessage, isReason } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";

const MODES = ["ranked", "prerelease", "casual"] as const;

export function MatchDetail({ id }: { id: number }) {
  const t = useTranslations("match");
  const history = useTranslations("history");
  const common = useTranslations("common");
  const locale = useLocale();
  const router = useRouter();
  const { query, sets } = useFilters();
  const client = useQueryClient();
  const [editing, setEditing] = useState(false);
  const matchQuery = useQuery({ queryKey: ["match", id], queryFn: () => api.match(id) });
  const match = matchQuery.data;

  const [mode, setMode] = useState("ranked");
  const [preSet, setPreSet] = useState("");
  const [preDeck, setPreDeck] = useState("");
  const [runChoice, setRunChoice] = useState("new");
  const [playerChoice, setPlayerChoice] = useState("auto");
  const [opponentChoice, setOpponentChoice] = useState("auto");
  const [coinCaller, setCoinCaller] = useState("unset");
  const [coinCall, setCoinCall] = useState("unset");
  const [coinResult, setCoinResult] = useState("unset");
  const [started, setStarted] = useState("unset");
  const [reason, setReason] = useState("unknown");

  useEffect(() => {
    if (!match) return;
    setMode(match.mode);
    setPreSet(match.prerelease_set || match.detected_set || match.set_code || "");
    setPreDeck("");
    setRunChoice(match.run_id ? String(match.run_id) : "new");
    setPlayerChoice(match.player_deck_override || "auto");
    setOpponentChoice(match.opponent_deck_override || "auto");
    setCoinCaller(match.coin_choice?.side || "unset");
    setCoinCall(match.coin_choice?.call || match.coin_call || "unset");
    setCoinResult(match.won_coin == null ? "unset" : match.won_coin ? "won" : "lost");
    setStarted(match.went_first == null ? "unset" : match.went_first ? "first" : "second");
    setReason(match.reason || "unknown");
  }, [match]);

  const archetypes = useQuery({
    queryKey: ["archetypes", match?.set_code ?? ""],
    queryFn: () => api.archetypes(match?.set_code ?? ""),
    enabled: Boolean(match?.set_code),
  });
  const prerelease = useQuery({
    queryKey: ["prerelease", preSet],
    queryFn: () => api.prereleaseDecks(preSet),
    enabled: mode === "prerelease" && Boolean(preSet),
  });
  const prereleaseSets = useQuery({
    queryKey: ["sets", "prerelease"],
    queryFn: () => api.sets(true),
    enabled: mode === "prerelease",
  });
  const runs = useQuery({
    queryKey: ["runs", preSet],
    queryFn: () => api.runs(preSet),
    enabled: mode === "prerelease" && Boolean(preSet),
  });
  const savedDecks = useQuery({ queryKey: ["my-decks"], queryFn: () => api.myDecks() });
  const decksT = useTranslations("mydecks");
  const chooseDeck = useMutation({
    mutationFn: (value: string) => api.updateMatch(id, { my_deck: value ? Number(value) : null }),
    onSuccess: (updated) => {
      client.setQueryData(["match", id], updated);
      void client.invalidateQueries({ queryKey: ["my-deck", updated.my_deck_id] });
      toast.success(t("saved"));
    },
    onError: () => toast.error(t("saveFailed")),
  });

  const save = useMutation({
    mutationFn: async () => {
      let runId = runChoice === "new" ? null : Number(runChoice);
      if (mode === "prerelease" && runChoice === "new") {
        const created = await api.createRun(preSet, preDeck);
        runId = created.id;
      }
      return api.updateMatch(id, {
        mode,
        opponent_deck: opponentChoice === "auto" ? "" : opponentChoice,
        ...(mode === "prerelease"
          ? { prerelease_set: preSet, run_id: runId }
          : { player_deck: playerChoice === "auto" ? "" : playerChoice }),
        ...(match?.manual
          ? {
              coin_caller: coinCaller === "unset" ? "" : coinCaller,
              coin_call: coinCall === "unset" ? "" : coinCall,
              won_coin: coinResult === "unset" ? null : coinResult === "won",
              went_first: started === "unset" ? null : started === "first",
              reason,
            }
          : {}),
      });
    },
    onSuccess: (updated) => {
      client.setQueryData(["match", id], updated);
      void client.invalidateQueries({ queryKey: ["matches"] });
      void client.invalidateQueries({ queryKey: ["runs"] });
      void client.invalidateQueries({ queryKey: ["summary"] });
      void client.invalidateQueries({ queryKey: ["decks"] });
      void client.invalidateQueries({ queryKey: ["matchups"] });
      void client.invalidateQueries({ queryKey: ["opponents"] });
      toast.success(t("saved"));
      setEditing(false);
    },
    onError: () => toast.error(t("saveFailed")),
  });
  const remove = useMutation({
    mutationFn: () => api.deleteMatch(id),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["matches"] });
      void client.invalidateQueries({ queryKey: ["runs"] });
      void client.invalidateQueries({ queryKey: ["summary"] });
      toast.success(t("deleted"));
      router.push(hrefWithQuery("/history", query));
    },
    onError: () => toast.error(t("deleteFailed")),
  });

  if (matchQuery.isLoading) return <p className="text-sm text-muted-foreground">{common("loading")}</p>;
  if (!match) return <p className="text-sm text-muted-foreground">{t("missing")}</p>;

  const names = new Map((archetypes.data ?? []).map((item) => [item.slug, item.name]));
  const label = (slug: string | null) => deckLabel(slug, names, common("unknown"));
  const registered = (prerelease.data?.decks ?? []).filter((item) => item.name);
  const listedSets = prereleaseSets.data ?? [];
  const setOptions =
    preSet && !listedSets.some((item) => item.code === preSet)
      ? [{ code: preSet, name: preSet, released_at: "", limitless_code: null }, ...listedSets]
      : listedSets;
  const runOptions = [
    ...(runs.data ?? []).map((run) => ({
      value: String(run.id),
      label: t("runOption", {
        deck: run.deck_name || t("emptyRun"),
        games: run.games,
      }),
    })),
    { value: "new", label: t("newRun") },
  ];

  const callerName = named(match.opponent, t("opponent"));
  const sides = match.sides;
  const counted = sides != null && sides.player.prizes != null && sides.opponent.prizes != null;
  const setCode = match.mode === "prerelease" ? match.prerelease_set || match.detected_set : match.set_code;
  const setLabel = sets.find((item) => item.code === setCode)?.name ?? setCode;
  const when = new Date(match.played_at).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
  const sided = match.reason ? endingMessage(match.reason, match.result) : null;
  const ending = sided
    ? history(sided)
    : match.reason
      ? isReason(match.reason)
        ? common(`reason.${match.reason}`)
        : match.reason
      : null;
  const you = sides?.player.name || common("you");
  const them = sides?.opponent.name || match.opponent;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-2">
          <Button variant="outline" className="w-fit" render={<Link href={hrefWithQuery("/history", query)} />}>
            {t("back")}
          </Button>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className={match.result === "win" ? "font-heading text-2xl font-medium text-win" : "font-heading text-2xl font-medium text-loss"}>
              {common(`result.${match.result}`)}
            </h1>
            <Badge variant="secondary">{common(`modes.${match.mode as "ranked"}`)}</Badge>
            <RankPoints delta={match.rank_delta} shared={match.rank_shared} />
            {setLabel ? <Badge variant="outline">{setLabel}</Badge> : null}
            {match.manual ? <Badge variant="outline">{t("noLog")}</Badge> : null}
          </div>
          <p className="text-sm text-muted-foreground">
            {[when, match.turns ? t("turnCount", { count: match.turns }) : null, ending]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {match.mode !== "prerelease" ? (
            <label className="flex w-fit items-center gap-2 text-sm">
              {decksT("yourList")}
              <select
                className="h-8 rounded-lg border border-input bg-transparent px-2"
                value={match.my_deck_override ?? ""}
                onChange={(event) => chooseDeck.mutate(event.target.value)}
              >
                <option value="">
                  {decksT("auto")}
                  {match.my_deck_name && match.my_deck_override == null ? ` · ${match.my_deck_name}` : ""}
                </option>
                {(savedDecks.data ?? []).map((deck) => (
                  <option key={deck.id} value={deck.id}>
                    {deck.name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
        </div>
        <Button variant="outline" onClick={() => setEditing(true)}>
          {t("edit")}
        </Button>
      </div>

      <Highlights match={match} you={you} them={them} />

      <Card>
        <CardContent className="flex flex-col gap-4">
          <div className="grid items-center gap-3 sm:grid-cols-[1fr_auto_1fr]">
            <div className="relative overflow-hidden">
              <ArtWash artKey={sides?.player.deck ?? match.player_deck} />
              <PlayerHeading name={you} deck={label(sides?.player.deck ?? match.player_deck)} badge={common("you")} align="left" />
            </div>
            <span className="text-center text-xs font-medium tracking-wide text-muted-foreground uppercase">{common("vs")}</span>
            <div className="relative overflow-hidden">
              <ArtWash artKey={sides?.opponent.deck ?? match.opponent_deck} align="left" />
              <PlayerHeading name={them} deck={label(sides?.opponent.deck ?? match.opponent_deck)} align="right" />
            </div>
          </div>
          {counted && sides ? (
            <div className="flex flex-col gap-3">
              <Compare label={t("prizes")} left={`${sides.player.prizes}/${match.prize_total}`} right={`${sides.opponent.prizes}/${match.prize_total}`} leftValue={sides.player.prizes ?? 0} rightValue={sides.opponent.prizes ?? 0} />
              <Compare label={t("knockouts")} left={String(sides.player.knockouts)} right={String(sides.opponent.knockouts)} leftValue={sides.player.knockouts ?? 0} rightValue={sides.opponent.knockouts ?? 0} />
              <Compare label={t("damage")} left={String(sides.player.damage)} right={String(sides.opponent.damage)} leftValue={sides.player.damage ?? 0} rightValue={sides.opponent.damage ?? 0} />
              <Compare label={t("attacks")} left={String(sides.player.attacks)} right={String(sides.opponent.attacks)} leftValue={sides.player.attacks ?? 0} rightValue={sides.opponent.attacks ?? 0} />
              <Compare label={t("trainers")} left={String(sides.player.trainers)} right={String(sides.opponent.trainers)} leftValue={sides.player.trainers ?? 0} rightValue={sides.opponent.trainers ?? 0} />
              <Compare label={t("energies")} left={String(sides.player.energies)} right={String(sides.opponent.energies)} leftValue={sides.player.energies ?? 0} rightValue={sides.opponent.energies ?? 0} />
              <Compare label={t("mulligans")} left={String(sides.player.mulligans)} right={String(sides.opponent.mulligans)} leftValue={sides.player.mulligans ?? 0} rightValue={sides.opponent.mulligans ?? 0} />
            </div>
          ) : null}
        </CardContent>
      </Card>

      {counted && sides && (sides.player.pokemon.length > 0 || sides.opponent.pokemon.length > 0) ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <PokemonUsed name={you} pokemon={sides.player.pokemon} title={t("pokemonUsed")} />
          <PokemonUsed name={them} pokemon={sides.opponent.pokemon} title={t("pokemonUsed")} />
        </div>
      ) : null}

      {match.opponent_list ? (
        <Card>
          <CardContent className="flex flex-col gap-3">
            <h2 className="text-sm font-medium">{t("typicalList")}</h2>
            <ul className="grid gap-1 sm:grid-cols-2">
              {match.opponent_list.cards.map((card) => (
                <li key={card.name} className={card.seen ? "text-sm" : "text-sm text-muted-foreground"}>
                  {card.seen ? "●" : "○"} {card.copies.toFixed(1)} {card.name}
                </li>
              ))}
            </ul>
            {match.opponent_list.extra.length ? (
              <p className="text-sm text-muted-foreground">
                {t("outsideList")}: {match.opponent_list.extra.join(", ")}
              </p>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {match.manual ? null : (
        <details className="rounded-xl bg-card ring-1 ring-foreground/10">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium">{t("logs")}</summary>
          <div className="flex flex-col gap-3 px-4 pb-4">
            {match.client_errors > 0 ? (
              <p className="text-sm text-muted-foreground">{t("errorCount", { count: match.client_errors })}</p>
            ) : null}
            <Tabs defaultValue="battle">
              <TabsList>
                <TabsTrigger value="battle">{t("log")}</TabsTrigger>
                <TabsTrigger value="client">{t("client")}</TabsTrigger>
              </TabsList>
              <TabsContent value="battle">
                <LogView text={match.battle_log ?? ""} mark={(line) => line.endsWith("'s Turn")} tone="turn" />
              </TabsContent>
              <TabsContent value="client">
                <LogView
                  text={match.client_log ?? ""}
                  mark={(line) => line.includes("NullReferenceException")}
                  tone="error"
                />
              </TabsContent>
            </Tabs>
          </div>
        </details>
      )}

      <Dialog open={editing} onOpenChange={setEditing}>
        <DialogContent className="overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{t("edit")}</DialogTitle>
          </DialogHeader>
          <div className="flex flex-wrap items-end gap-3">
          <Field label={t("mode")}>
            <Choice
              value={mode}
              onChange={(value) => {
                setMode(value);
                if (value === "prerelease" && !preSet) {
                  setPreSet(match.detected_set || match.set_code || "");
                }
              }}
              options={MODES.map((item) => ({ value: item, label: common(`modes.${item}`) }))}
            />
          </Field>
          {mode === "prerelease" ? (
            <>
              <Field label={t("set")}>
                <Choice
                  value={preSet}
                  onChange={(value) => {
                    setPreSet(value);
                    setPreDeck("");
                    setRunChoice("new");
                    setOpponentChoice("auto");
                  }}
                  options={setOptions.map((item) => ({ value: item.code, label: item.name }))}
                />
              </Field>
              <Field label={t("run")}>
                <Choice value={runChoice} onChange={setRunChoice} options={runOptions} />
              </Field>
              {runChoice === "new" ? (
                <Field label={t("prereleaseDeck")}>
                  <Choice
                    value={preDeck || "none"}
                    onChange={(value) => setPreDeck(value === "none" ? "" : value)}
                    options={[
                      { value: "none", label: "—" },
                      ...registered.map((item) => ({ value: item.name, label: item.name })),
                    ]}
                  />
                </Field>
              ) : null}
              {prerelease.isSuccess && registered.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  {t("noDecks")}{" "}
                  <Link className="underline" href={hrefWithQuery("/prerelease", `set=${preSet}&mode=${mode}`)}>
                    {t("register")}
                  </Link>
                </p>
              ) : null}
            </>
          ) : (
            <Field label={t("yourDeck")}>
              <DeckChoice
                value={playerChoice}
                onChange={setPlayerChoice}
                archetypes={archetypes.data ?? []}
                extra={match.player_deck_guess}
                automatic={t("automatic")}
                unknown={common("unknown")}
              />
            </Field>
          )}
          {match.manual ? (
            <>
              <Field label={history("ending")}>
                <Choice
                  value={reason}
                  onChange={setReason}
                  options={[
                    { value: "unknown", label: "—" },
                    ...ENDINGS.map((item) => ({
                      value: item,
                      label: history(endingMessage(item, match.result) ?? "endingWin.concede"),
                    })),
                  ]}
                />
              </Field>
              <Field label={t("whoCalled")}>
                <Choice
                  value={coinCaller}
                  onChange={setCoinCaller}
                  options={[
                    { value: "unset", label: "—" },
                    { value: "player", label: common("you") },
                    { value: "opponent", label: callerName },
                  ]}
                />
              </Field>
              <Field label={t("choice")}>
                <Choice
                  value={coinCall}
                  onChange={setCoinCall}
                  options={[
                    { value: "unset", label: "—" },
                    { value: "heads", label: t("heads") },
                    { value: "tails", label: t("tails") },
                  ]}
                />
              </Field>
              <Field label={t("coinResult")}>
                <Choice
                  value={coinResult}
                  onChange={setCoinResult}
                  options={[
                    { value: "unset", label: "—" },
                    { value: "won", label: history("wonCoinBadge") },
                    { value: "lost", label: history("lostCoinBadge") },
                  ]}
                />
              </Field>
              <Field label={t("whoStarted")}>
                <Choice
                  value={started}
                  onChange={setStarted}
                  options={[
                    { value: "unset", label: "—" },
                    { value: "first", label: t("youWentFirst") },
                    { value: "second", label: t("opponentWentFirst") },
                  ]}
                />
              </Field>
            </>
          ) : null}
          <Field label={t("oppDeck")}>
            {mode === "prerelease" ? (
              <Choice
                value={registered.some((item) => item.name === opponentChoice) ? opponentChoice : "auto"}
                onChange={setOpponentChoice}
                options={[
                  { value: "auto", label: t("automatic") },
                  ...registered.map((item) => ({ value: item.name, label: item.name })),
                ]}
              />
            ) : (
              <DeckChoice
                value={opponentChoice}
                onChange={setOpponentChoice}
                archetypes={archetypes.data ?? []}
                extra={match.opponent_deck_guess}
                automatic={t("automatic")}
                unknown={common("unknown")}
              />
            )}
          </Field>
          </div>
          <DialogFooter>
            {match.manual ? (
              <Button
                variant="outline"
                disabled={remove.isPending}
                onClick={() => {
                  if (window.confirm(t("deleteConfirm"))) remove.mutate();
                }}
              >
                {t("delete")}
              </Button>
            ) : null}
            <Button disabled={save.isPending} onClick={() => save.mutate()}>
              {t("save")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function named(value: string | null | undefined, fallback: string) {
  const cleaned = (value || "").trim();
  if (!cleaned || cleaned === "unknown") return fallback;
  return cleaned;
}

function Highlights({ match, you, them }: { match: Match; you: string; them: string }) {
  const t = useTranslations("match");
  const history = useTranslations("history");
  const common = useTranslations("common");
  const sides = match.sides;
  const hits = [sides?.player.biggest_hit, sides?.opponent.biggest_hit].filter((hit) => hit != null);
  const biggest = hits.sort((left, right) => right.damage - left.damage)[0];
  const yours = sides?.player.damage;
  const theirs = sides?.opponent.damage;
  const leader =
    yours == null || theirs == null ? null : yours === theirs ? `${you} · ${them}` : yours > theirs ? you : them;
  const knockout = sides?.first_knockout;
  const choice = match.coin_choice;
  const caller = choice
    ? choice.side === "player"
      ? common("you")
      : named(them, t("opponent"))
    : null;
  const coin = [
    caller && choice ? `${caller} · ${history(choice.call)}` : null,
    match.won_coin == null ? null : history(match.won_coin ? "wonCoinBadge" : "lostCoinBadge"),
    match.went_first == null ? null : t(match.went_first ? "youStarted" : "opponentStarted"),
  ]
    .filter(Boolean)
    .join(" · ");
  const cards = [
    biggest ? { label: t("biggestHit"), value: `${biggest.pokemon} · ${biggest.attack} · ${biggest.damage}`, art: biggest.pokemon } : null,
    leader && yours != null ? { label: t("mostDamage"), value: `${leader} · ${Math.max(yours, theirs ?? 0)}`, art: null } : null,
    knockout ? { label: t("firstKnockout"), value: `${knockout.pokemon} · ${knockout.by}`, art: knockout.pokemon } : null,
    coin ? { label: t("coin"), value: coin, art: null } : null,
  ].filter((item) => item != null);
  if (cards.length === 0) return null;
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((item) => (
        <Card key={item.label} size="sm" className="relative overflow-hidden">
          <ArtWash artKey={item.art} />
          <CardHeader className="relative">
            <CardTitle className="text-muted-foreground">{item.label}</CardTitle>
            <p>{item.value}</p>
          </CardHeader>
        </Card>
      ))}
    </div>
  );
}

function PlayerHeading({
  name,
  deck,
  badge,
  align,
}: {
  name: string;
  deck: string;
  badge?: string;
  align: "left" | "right";
}) {
  const mark = align === "right" ? "bg-opponent" : "bg-you";
  return (
    <div className={align === "right" ? "sm:text-right" : undefined}>
      <div className={align === "right" ? "flex items-center gap-2 sm:justify-end" : "flex items-center gap-2"}>
        {align === "left" ? <span className={`h-4 w-1 rounded-full ${mark}`} /> : null}
        <span className="font-medium">{name}</span>
        {badge ? <Badge variant="secondary">{badge}</Badge> : null}
        {align === "right" ? <span className={`h-4 w-1 rounded-full ${mark}`} /> : null}
      </div>
      <p className="text-sm text-muted-foreground">{deck}</p>
    </div>
  );
}

function Compare({
  label,
  left,
  right,
  leftValue,
  rightValue,
}: {
  label: string;
  left: string;
  right: string;
  leftValue: number;
  rightValue: number;
}) {
  const scale = Math.max(leftValue, rightValue, 1);
  const leftShare = (leftValue / scale) * 100;
  const rightShare = (rightValue / scale) * 100;
  return (
    <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
      <div className="flex flex-col items-end gap-1">
        <span className="text-sm font-medium tabular-nums text-you">{left}</span>
        <div className="flex h-2 w-full justify-end overflow-hidden rounded-full bg-muted">
          <div className="h-full rounded-full bg-you" style={{ width: `${leftShare}%` }} />
        </div>
      </div>
      <span className="w-20 text-center text-xs text-muted-foreground">{label}</span>
      <div className="flex flex-col items-start gap-1">
        <span className="text-sm font-medium tabular-nums text-opponent">{right}</span>
        <div className="flex h-2 w-full overflow-hidden rounded-full bg-muted">
          <div className="h-full rounded-full bg-opponent" style={{ width: `${rightShare}%` }} />
        </div>
      </div>
    </div>
  );
}

function PokemonUsed({ name, pokemon, title }: { name: string; pokemon: string[]; title: string }) {
  if (pokemon.length === 0) return null;
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="text-muted-foreground">
          {name} · {title}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-wrap gap-1.5">
        {pokemon.map((item) => (
          <Badge key={item} variant="outline">
            {item}
          </Badge>
        ))}
      </CardContent>
    </Card>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="grid gap-1 text-xs text-muted-foreground">
      {label}
      {children}
    </label>
  );
}

function Choice({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  const labels = new Map(options.map((item) => [item.value, item.label]));
  const current = options.some((item) => item.value === value) ? value : options[0]?.value ?? "";
  return (
    <Select
      value={current}
      onValueChange={(next) => {
        if (next) onChange(next);
      }}
    >
      <SelectTrigger className="min-w-44">
        <SelectValue>{(selected: string | null) => labels.get(selected ?? "") ?? selected}</SelectValue>
      </SelectTrigger>
      <SelectContent>
        {options.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function DeckChoice({
  value,
  onChange,
  archetypes,
  extra,
  automatic,
  unknown,
}: {
  value: string;
  onChange: (value: string) => void;
  archetypes: Archetype[];
  extra: string | null;
  automatic: string;
  unknown: string;
}) {
  const options = [{ value: "auto", label: automatic }];
  const seen = new Set<string>();
  for (const item of archetypes) {
    seen.add(item.slug);
    options.push({ value: item.slug, label: item.name });
  }
  if (extra && extra !== "unknown" && !seen.has(extra) && value !== extra) {
    options.push({ value: extra, label: deckLabel(extra, new Map(), unknown) });
  }
  if (value !== "auto" && !options.some((item) => item.value === value)) {
    options.push({ value, label: deckLabel(value, new Map(archetypes.map((item) => [item.slug, item.name])), unknown) });
  }
  return <Choice value={value} onChange={onChange} options={options} />;
}

function LogView({
  text,
  mark,
  tone,
}: {
  text: string;
  mark: (line: string) => boolean;
  tone: "turn" | "error";
}) {
  const lines = text ? text.split("\n") : [];
  return (
    <pre className="mt-3 max-h-[32rem] overflow-auto rounded-lg bg-muted/40 p-3 font-mono text-xs leading-5">
      {lines.map((line, index) => (
        <div
          key={index}
          className={mark(line) ? (tone === "error" ? "bg-muted" : "bg-primary/10") : undefined}
        >
          {line || " "}
        </div>
      ))}
    </pre>
  );
}
