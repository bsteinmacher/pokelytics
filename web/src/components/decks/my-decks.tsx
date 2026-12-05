"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ClipboardPaste } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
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
      toast.success(t("saved"));
      if (saved.warning) toast.message(t("totalWarning", { count: saved.total, stated: saved.stated ?? 60 }));
    },
    onError: (error: Error) => {
      toast.error(error.message.startsWith("400") ? t("notAList") : t("saveFailed"));
    },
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
          <label className="grid gap-1 text-xs text-muted-foreground">
            {t("list")}
            <textarea
              value={text}
              onChange={(event) => setText(event.target.value)}
              rows={12}
              autoFocus
              className="rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-xs"
            />
          </label>
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              className="size-4 shrink-0"
              checked={variant}
              aria-label={t("variantName")}
              onChange={(event) => setVariant(event.target.checked)}
            />
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              disabled={!variant}
              placeholder={t("variantName")}
              aria-label={t("variantName")}
              className="h-8 min-w-0 flex-1 rounded-lg border border-input bg-transparent px-2.5 text-sm text-foreground disabled:opacity-50"
            />
          </div>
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
