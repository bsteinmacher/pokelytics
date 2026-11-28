"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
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
  const [result, setResult] = useState<"win" | "loss">("win");
  const [opponent, setOpponent] = useState("");
  const [mode, setMode] = useState(defaultMode === "all" ? "ranked" : defaultMode);
  const [setCode, setSetCode] = useState(defaultSet === "all" ? "" : defaultSet);
  const [runChoice, setRunChoice] = useState("new");
  const [runTouched, setRunTouched] = useState(false);
  const [deck, setDeck] = useState("");
  const [coinCall, setCoinCall] = useState("unset");
  const [gotIt, setGotIt] = useState("unset");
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
  const registered = (decks.data?.decks ?? []).filter((item) => item.name);
  const openRun = (runs.data ?? []).find((run) => run.games < 5);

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
        opponent,
        mode,
        coin_call: coinCall === "unset" ? null : coinCall,
        won_coin: gotIt === "unset" ? null : gotIt === "yes",
        went_first: started === "unset" ? null : started === "first",
        set_code: chosenSet || undefined,
        prerelease_set: mode === "prerelease" ? chosenSet : undefined,
        run_id: runId,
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
          setCoinCall("unset");
          setGotIt("unset");
          setStarted("unset");
        }
      }}
    >
      <DialogTrigger render={<Button variant="outline" />}>
        <Plus />
        {t("add")}
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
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
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("playedAt")}
            <Input type="datetime-local" value={playedAt} onChange={(event) => setPlayedAt(event.target.value)} required />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("result")}
            <Choice
              value={result}
              onChange={(value) => setResult(value as "win" | "loss")}
              options={[
                { value: "win", label: common("result.win") },
                { value: "loss", label: common("result.loss") },
              ]}
            />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("opponent")}
            <Input
              value={opponent}
              placeholder={t("opponentOptional")}
              onChange={(event) => setOpponent(event.target.value)}
            />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("coinCall")}
            <Choice
              value={coinCall}
              onChange={setCoinCall}
              options={[
                { value: "unset", label: "—" },
                { value: "heads", label: t("heads") },
                { value: "tails", label: t("tails") },
              ]}
            />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("gotItQuestion")}
            <Choice
              value={gotIt}
              onChange={setGotIt}
              options={[
                { value: "unset", label: "—" },
                { value: "yes", label: t("gotIt") },
                { value: "no", label: t("missedIt") },
              ]}
            />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("whoStarted")}
            <Choice
              value={started}
              onChange={setStarted}
              options={[
                { value: "unset", label: "—" },
                { value: "first", label: common("turnOrder.first") },
                { value: "second", label: common("turnOrder.second") },
              ]}
            />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("mode")}
            <Choice
              value={mode}
              onChange={setMode}
              options={MODES.map((item) => ({ value: item, label: common(`modes.${item}`) }))}
            />
          </label>
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("set")}
            <Choice
              value={chosenSet}
              onChange={(value) => {
                setSetCode(value);
                setRunChoice("new");
                setDeck("");
              }}
              options={sets.map((item) => ({ value: item.code, label: item.name }))}
            />
          </label>
          {mode === "prerelease" ? (
            <>
              <label className="grid gap-1 text-xs text-muted-foreground">
                {t("run")}
                <Choice
                  value={runChoice}
                  onChange={(value) => {
                    setRunTouched(true);
                    setRunChoice(value);
                  }}
                  options={runOptions}
                />
              </label>
              {runChoice === "new" ? (
                <label className="grid gap-1 text-xs text-muted-foreground">
                  {t("deck")}
                  <Choice
                    value={deck || "none"}
                    onChange={(value) => setDeck(value === "none" ? "" : value)}
                    options={[
                      { value: "none", label: "—" },
                      ...registered.map((item) => ({ value: item.name, label: item.name })),
                    ]}
                  />
                </label>
              ) : null}
            </>
          ) : null}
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
