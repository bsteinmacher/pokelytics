"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type Archetype } from "@/lib/api";
import { deckLabel, isReason } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";

const MODES = ["ranked", "prerelease", "casual"] as const;

export function MatchDetail({ id }: { id: number }) {
  const t = useTranslations("match");
  const common = useTranslations("common");
  const { query } = useFilters();
  const client = useQueryClient();
  const matchQuery = useQuery({ queryKey: ["match", id], queryFn: () => api.match(id) });
  const match = matchQuery.data;

  const [mode, setMode] = useState("ranked");
  const [preSet, setPreSet] = useState("");
  const [preDeck, setPreDeck] = useState("");
  const [runChoice, setRunChoice] = useState("new");
  const [playerChoice, setPlayerChoice] = useState("auto");
  const [opponentChoice, setOpponentChoice] = useState("auto");

  useEffect(() => {
    if (!match) return;
    setMode(match.mode);
    setPreSet(match.prerelease_set || match.detected_set || match.set_code || "");
    setPreDeck("");
    setRunChoice(match.run_id ? String(match.run_id) : "new");
    setPlayerChoice(match.player_deck_override || "auto");
    setOpponentChoice(match.opponent_deck_override || "auto");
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

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="outline" render={<Link href={hrefWithQuery("/", query)} />}>
          {t("back")}
        </Button>
        <h1 className={match.result === "win" ? "font-heading text-xl font-medium text-win" : "font-heading text-xl font-medium text-loss"}>
          {common(`result.${match.result}`)} · {match.opponent}
        </h1>
        <Badge variant="secondary">{common(`modes.${match.mode as "ranked"}`)}</Badge>
        {match.manual ? <Badge variant="outline">{t("noLog")}</Badge> : null}
        {match.manual ? (
          <Button variant="outline" disabled={remove.isPending} onClick={() => remove.mutate()}>
            {t("delete")}
          </Button>
        ) : null}
      </div>

      {match.manual ? null : (
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Fact title={t("reason")} value={isReason(match.reason) ? common(`reason.${match.reason}`) : match.reason} />
        <Fact title={t("coin")} value={match.won_coin ? common("coin.won") : common("coin.lost")} />
        <Fact title={t("turn")} value={match.went_first ? common("turnOrder.first") : common("turnOrder.second")} />
        <Fact title={t("prizes")} value={`${match.player_prizes} / ${match.opponent_prizes}`} />
        <Fact title={t("mulligans")} value={`${match.player_mulligans} / ${match.opponent_mulligans}`} />
        <Fact title={t("turns")} value={String(match.turns)} />
        <Fact title={t("errors")} value={String(match.client_errors)} />
      </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t("yourDeck")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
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
          <Field label={t("oppDeck")}>
            <DeckChoice
              value={opponentChoice}
              onChange={setOpponentChoice}
              archetypes={archetypes.data ?? []}
              extra={match.opponent_deck_guess}
              automatic={t("automatic")}
              unknown={common("unknown")}
            />
          </Field>
          <Button disabled={save.isPending} onClick={() => save.mutate()}>
            {t("save")}
          </Button>
          <p className="w-full text-sm text-muted-foreground">
            {label(match.player_deck)} {common("vs")} {label(match.opponent_deck)}
          </p>
        </CardContent>
      </Card>

      {match.manual ? null : (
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
      )}
    </div>
  );
}

function Fact({ title, value }: { title: string; value: string }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="text-muted-foreground">{title}</CardTitle>
        <p className="tabular-nums">{value}</p>
      </CardHeader>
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
          className={
            mark(line) ? (tone === "error" ? "bg-destructive/15" : "bg-primary/10") : undefined
          }
        >
          {line || " "}
        </div>
      ))}
    </pre>
  );
}
