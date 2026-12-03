"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useFilters } from "@/lib/filters";

export function PrereleasePage() {
  const t = useTranslations("prerelease");
  const { setCode, ready, sets } = useFilters();
  const client = useQueryClient();
  const named = sets.find((item) => item.code === setCode)?.name;
  const query = useQuery({
    queryKey: ["prerelease", setCode],
    queryFn: () => api.prereleaseDecks(setCode),
    enabled: ready && setCode !== "all",
  });
  const [names, setNames] = useState(["", "", "", ""]);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    if (!query.data) return;
    setNames(query.data.decks.map((item) => item.name));
    setUnavailable(!query.data.available);
  }, [query.data]);

  const save = useMutation({
    mutationFn: () => api.savePrereleaseDecks(setCode, names, !unavailable),
    onSuccess: (saved) => {
      client.setQueryData(["prerelease", setCode], saved);
      void client.invalidateQueries({ queryKey: ["sets"] });
      toast.success(t("saved"));
    },
    onError: () => toast.error(t("saveFailed")),
  });

  return (
    <section className="flex max-w-3xl flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("hint")}</p>
      </header>
      {!ready || setCode === "all" ? (
        <p className="text-sm text-muted-foreground">{t("pickSet")}</p>
      ) : (
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <p className="text-sm font-medium">{named ?? setCode}</p>
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={unavailable}
              onChange={(event) => setUnavailable(event.target.checked)}
            />
            <span>
              {t("unavailable")}
              <span className="block text-xs text-muted-foreground">{t("unavailableHint")}</span>
            </span>
          </label>
          {names.map((name, index) => (
            <label key={index} className="grid gap-1 text-xs text-muted-foreground">
              {t("slot", { slot: index + 1 })}
              <Input
                value={name}
                disabled={unavailable}
                onChange={(event) => {
                  const next = [...names];
                  next[index] = event.target.value;
                  setNames(next);
                }}
              />
            </label>
          ))}
          <Button type="submit" disabled={save.isPending} className="w-fit">
            {t("save")}
          </Button>
        </form>
      )}
      {query.data?.lists?.length ? (
        <div className="flex flex-col gap-2">
          <h2 className="text-sm font-medium">{t("baseLists")}</h2>
          {query.data.lists.map((deck) => (
            <details key={deck.name} className="rounded-lg border border-input px-3 py-2">
              <summary className="cursor-pointer text-sm">{deck.name}</summary>
              <ul className="mt-2 flex flex-col gap-1 text-sm text-muted-foreground">
                {deck.cards.map((card) => (
                  <li key={`${deck.name}-${card.printed}-${card.name}`}>
                    {t("copies", { count: card.count })} {card.name}
                    <span className="ml-2 text-xs">{card.printed}</span>
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </div>
      ) : null}
    </section>
  );
}
