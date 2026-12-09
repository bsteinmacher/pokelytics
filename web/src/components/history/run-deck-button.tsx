"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PencilIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";
import { ArtPicker } from "@/components/art/deck-art";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, SelectChoice } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { api, type Run } from "@/lib/api";
import { invalidateMatchQueries } from "@/lib/query";

/** Button and dialog for editing a Build & Battle run's deck name and art. */
export function RunDeckButton({ run }: { run: Run }) {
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
      invalidateMatchQueries(client);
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
            <SelectChoice value={choice} onChange={setChoice} options={options} fallbackValue="other" />
            <Field label={t("mainPokemon")}>
              <Input
                value={pokemon}
                disabled={choice !== "other"}
                onChange={(event) => setPokemon(event.target.value)}
              />
            </Field>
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
