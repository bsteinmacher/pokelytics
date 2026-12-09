"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ClipboardPaste } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";
import {
  DeckListTextarea,
  DeckVariantInput,
  notifyDeckError,
  notifyDeckSaved,
} from "@/components/decks/deck-list-fields";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { api } from "@/lib/api";

export function ImportDeckButton() {
  const t = useTranslations("mydecks");
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [variant, setVariant] = useState(false);
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const save = useMutation({
    mutationFn: (list: { name: string; text: string }) => api.saveMyDeck(list),
    onSuccess: (saved) => {
      setVariant(false);
      setName("");
      setText("");
      setOpen(false);
      void client.invalidateQueries({ queryKey: ["my-decks"] });
      void client.invalidateQueries({ queryKey: ["decks"] });
      notifyDeckSaved(saved, t);
    },
    onError: (error: Error) => notifyDeckError(error, t),
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) {
          setVariant(false);
          setName("");
          setText("");
        }
      }}
    >
      <DialogTrigger render={<Button variant="outline" />}>
        <ClipboardPaste />
        {t("import")}
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t("import")}</DialogTitle>
        </DialogHeader>
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate({ name: variant ? name.trim() : "", text });
          }}
        >
          <DeckListTextarea label={t("list")} value={text} onChange={setText} autoFocus />
          <DeckVariantInput
            variant={variant}
            onVariantChange={setVariant}
            name={name}
            onNameChange={setName}
            label={t("variantName")}
          />
          <DialogFooter>
            <Button type="submit" disabled={save.isPending || !text.trim() || (variant && !name.trim())}>
              {t("save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
