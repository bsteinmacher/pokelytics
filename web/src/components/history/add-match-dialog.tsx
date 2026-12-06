"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/lib/api";
import { ENDINGS, endingMessage } from "@/lib/format";

const MODES = ["ranked", "prerelease", "casual"] as const;

function nowLocal() {
  const date = new Date();
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function AddMatchDialog({
  defaultSet,
  defaultMode,
}: {
  defaultSet: string;
  defaultMode: string;
}) {
  const t = useTranslations("history");
  const common = useTranslations("common");
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [playedAt, setPlayedAt] = useState(nowLocal);
  const [mode, setMode] = useState(defaultMode === "all" ? "ranked" : defaultMode);
  const [setCode, setSetCode] = useState(defaultSet === "all" ? "" : defaultSet);
  const [runChoice, setRunChoice] = useState("new");
  const [runTouched, setRunTouched] = useState(false);
  const [deck, setDeck] = useState("");
  const [opponentDeck, setOpponentDeck] = useState("");
  const [result, setResult] = useState<"win" | "loss">("win");
  const [reason, setReason] = useState("unknown");
  const [opponent, setOpponent] = useState("");
  const [coinCaller, setCoinCaller] = useState("unset");
  const [coinCall, setCoinCall] = useState("unset");
  const [coinResult, setCoinResult] = useState("unset");
  const [started, setStarted] = useState("unset");

  const allSets = useQuery({ queryKey: ["sets"], queryFn: () => api.sets() });
  const prereleaseSets = useQuery({
    queryKey: ["sets", "prerelease"],
    queryFn: () => api.sets(true),
    enabled: open && mode === "prerelease",
  });
  const sets = mode === "prerelease" ? (prereleaseSets.data ?? []) : (allSets.data ?? []);
  const chosenSet = sets.some((item) => item.code === setCode) ? setCode : (sets[0]?.code ?? "");
  const decks = useQuery({
    queryKey: ["prerelease", chosenSet],
    queryFn: () => api.prereleaseDecks(chosenSet),
    enabled: open && mode === "prerelease" && Boolean(chosenSet),
  });
  const runs = useQuery({
    queryKey: ["runs", chosenSet],
    queryFn: () => api.runs(chosenSet),
    enabled: open && mode === "prerelease" && Boolean(chosenSet),
  });
  const archetypes = useQuery({
    queryKey: ["archetypes", chosenSet],
    queryFn: () => api.archetypes(chosenSet),
    enabled: open && mode !== "prerelease" && Boolean(chosenSet),
  });
  const registered = (decks.data?.decks ?? []).filter((item) => item.name);
  const openRun = (runs.data ?? []).find((run) => run.games < 5);
  const chosenRun = (runs.data ?? []).find((run) => String(run.id) === runChoice);
  const callerName = opponent.trim() || t("opponent");

  useEffect(() => {
    if (!open || mode !== "prerelease" || runTouched || !openRun) return;
    setRunChoice(String(openRun.id));
  }, [open, mode, runTouched, openRun]);

  const save = useMutation({
    mutationFn: async () => {
      let runId: number | undefined;
      if (mode === "prerelease" && runChoice === "new") {
        const created = await api.createRun(chosenSet, deck);
        runId = created.id;
      } else if (mode === "prerelease" && runChoice !== "new") {
        runId = Number(runChoice);
      }
      return api.createMatch({
        played_at: playedAt.length === 16 ? `${playedAt}:00` : playedAt,
        result,
        reason: reason === "unknown" ? undefined : reason,
        opponent,
        mode,
        coin_caller: coinCaller === "unset" ? null : coinCaller,
        coin_call: coinCall === "unset" ? null : coinCall,
        won_coin: coinResult === "unset" ? null : coinResult === "won",
        went_first: started === "unset" ? null : started === "first",
        set_code: chosenSet || undefined,
        prerelease_set: mode === "prerelease" ? chosenSet : undefined,
        run_id: runId,
        player_deck: mode === "prerelease" ? undefined : deck || undefined,
        opponent_deck: opponentDeck || undefined,
      });
    },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["matches"] });
      void client.invalidateQueries({ queryKey: ["runs"] });
      void client.invalidateQueries({ queryKey: ["summary"] });
      void client.invalidateQueries({ queryKey: ["decks"] });
      void client.invalidateQueries({ queryKey: ["matchups"] });
      void client.invalidateQueries({ queryKey: ["opponents"] });
      setOpen(false);
      toast.success(t("added"));
    },
    onError: () => toast.error(t("addFailed")),
  });

  const runOptions = [
    ...(runs.data ?? []).map((run) => ({
      value: String(run.id),
      label: t("runOption", { deck: run.deck_name || t("emptyRun"), games: run.games }),
    })),
    { value: "new", label: t("newRun") },
  ];
  const blank = { value: "none", label: "—" };
  const archetypeOptions = [
    blank,
    ...(archetypes.data ?? []).map((item) => ({ value: item.slug, label: item.name })),
  ];
  const prereleaseDeckOptions = [blank, ...registered.map((item) => ({ value: item.name, label: item.name }))];

  function changeMode(value: string) {
    setMode(value);
    setSetCode("");
    setRunChoice("new");
    setRunTouched(false);
    setDeck("");
    setOpponentDeck("");
  }

  function changeSet(value: string) {
    setSetCode(value);
    setRunChoice("new");
    setRunTouched(false);
    setDeck("");
    setOpponentDeck("");
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (next) {
          setPlayedAt(nowLocal());
          setMode(defaultMode === "all" ? "ranked" : defaultMode);
          setSetCode(defaultSet === "all" ? "" : defaultSet);
          setRunChoice("new");
          setRunTouched(false);
          setDeck("");
          setOpponentDeck("");
          setResult("win");
          setReason("unknown");
          setOpponent("");
          setCoinCaller("unset");
          setCoinCall("unset");
          setCoinResult("unset");
          setStarted("unset");
        }
      }}
    >
      <DialogTrigger render={<Button variant="outline" />}>
        <Plus />
        {t("add")}
      </DialogTrigger>
      <DialogContent className="overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("addTitle")}</DialogTitle>
        </DialogHeader>
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <Field label={t("playedAt")}>
            <Input type="datetime-local" value={playedAt} onChange={(event) => setPlayedAt(event.target.value)} required />
          </Field>
          <Field label={t("mode")}>
            <Choice
              value={mode}
              onChange={changeMode}
              options={MODES.map((item) => ({ value: item, label: common(`modes.${item}`) }))}
            />
          </Field>
          <Field label={t("set")}>
            <Choice
              value={chosenSet}
              onChange={changeSet}
              options={sets.map((item) => ({ value: item.code, label: item.name }))}
            />
          </Field>
          {mode === "prerelease" ? (
            <Field label={t("run")}>
              <Choice
                value={runChoice}
                onChange={(value) => {
                  setRunTouched(true);
                  setRunChoice(value);
                  setDeck("");
                }}
                options={runOptions}
              />
            </Field>
          ) : null}
          {mode === "prerelease" && runChoice !== "new" ? (
            <Field label={t("deck")}>
              <Input value={chosenRun?.deck_name || t("emptyRun")} disabled readOnly />
            </Field>
          ) : (
            <Field label={t("deck")}>
              <Choice
                value={deck || "none"}
                onChange={(value) => setDeck(value === "none" ? "" : value)}
                options={mode === "prerelease" ? prereleaseDeckOptions : archetypeOptions}
              />
            </Field>
          )}
          <Field label={t("opponentDeck")}>
            <Choice
              value={opponentDeck || "none"}
              onChange={(value) => setOpponentDeck(value === "none" ? "" : value)}
              options={mode === "prerelease" ? prereleaseDeckOptions : archetypeOptions}
            />
          </Field>
          <Field label={t("result")}>
            <Choice
              value={result}
              onChange={(value) => setResult(value as "win" | "loss")}
              options={[
                { value: "win", label: common("result.win") },
                { value: "loss", label: common("result.loss") },
              ]}
            />
          </Field>
          <Field label={t("ending")}>
            <Choice
              value={reason}
              onChange={setReason}
              options={[
                { value: "unknown", label: "—" },
                ...ENDINGS.map((item) => ({
                  value: item,
                  label: t(endingMessage(item, result) ?? "endingWin.concede"),
                })),
              ]}
            />
          </Field>
          <Field label={t("opponent")}>
            <Input
              value={opponent}
              placeholder={t("opponentOptional")}
              onChange={(event) => setOpponent(event.target.value)}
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
                { value: "won", label: t("wonCoinBadge") },
                { value: "lost", label: t("lostCoinBadge") },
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
          <DialogFooter className="mt-2">
            <Button type="submit" disabled={save.isPending || !chosenSet || (mode === "prerelease" && runChoice === "new" && !deck)}>
              {t("add")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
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
  const current = options.some((item) => item.value === value) ? value : (options[0]?.value ?? "");
  return (
    <Select value={current} onValueChange={(next) => { if (next) onChange(next); }}>
      <SelectTrigger className="w-full">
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
