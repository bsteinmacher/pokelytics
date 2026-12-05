"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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
} from "@/components/ui/dialog";
import { api, type MyDeckCard } from "@/lib/api";
import { deckLabel } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

const SECTIONS = [
  ["pokemon", "Pokémon"],
  ["trainer", "Trainer"],
  ["energy", "Energy"],
] as const;

function deckText(cards: MyDeckCard[]) {
  const lines: string[] = [];
  for (const [section, title] of SECTIONS) {
    const group = cards.filter((card) => card.section === section);
    if (!group.length) continue;
    lines.push(`${title}: ${group.length}`);
    for (const card of group) {
      lines.push(`${card.count} ${card.name} ${card.set_code} ${card.number}`);
    }
    lines.push("");
  }
  return lines.join("\n").trim();
}

export function DeckDetail({ id }: { id: number }) {
  const t = useTranslations("mydecks");
  const stats = useTranslations("stats");
  const names = useArchetypeNames("all", true);
  const { query: filters } = useFilters();
  const client = useQueryClient();
  const router = useRouter();
  const query = useQuery({ queryKey: ["my-deck", id], queryFn: () => api.myDeck(id) });
  const archetypes = useQuery({ queryKey: ["archetypes", ""], queryFn: () => api.archetypes("") });
  const deck = query.data;
  const options = [...new Map((archetypes.data ?? []).map((item) => [item.slug, item])).values()].sort((a, b) =>
    a.name.localeCompare(b.name),
  );
  const [editing, setEditing] = useState(false);
  const [slug, setSlug] = useState("");
  const [variant, setVariant] = useState(false);
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const archive = useMutation({
    mutationFn: () => api.archiveMyDeck(id),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["my-decks"] });
      toast.success(t("saved"));
      router.push("/decks");
    },
    onError: () => toast.error(t("saveFailed")),
  });
  const save = useMutation({
    mutationFn: () => {
      const picked = options.find((item) => item.slug === slug);
      return api.updateMyDeck(id, {
        name: variant ? name.trim() : (picked?.name ?? name),
        archetype: slug || deck?.archetype || null,
        text,
      });
    },
    onSuccess: (saved) => {
      setEditing(false);
      void client.invalidateQueries({ queryKey: ["my-deck", id] });
      void client.invalidateQueries({ queryKey: ["my-decks"] });
      toast.success(t("saved"));
      if (saved.warning) toast.message(t("totalWarning", { count: saved.total, stated: saved.stated ?? 60 }));
    },
    onError: (error: Error) => {
      toast.error(error.message.startsWith("400") ? t("notAList") : t("saveFailed"));
    },
  });
  if (!deck) {
    return <p className="text-sm text-muted-foreground">{query.isLoading ? "…" : t("empty")}</p>;
  }
  const rate = (value: number | null) => (value == null ? "—" : t("winRate", { rate: value }));

  function openEdit() {
    const selected = deck?.archetype || options.find((item) => item.name === deck?.name)?.slug || "";
    const official = options.find((item) => item.slug === selected)?.name;
    const custom = Boolean(official) && deck?.name !== official;
    setSlug(selected);
    setVariant(custom);
    setName(custom ? (deck?.name ?? "") : "");
    setText(deckText(deck?.cards ?? []));
    setEditing(true);
  }

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-2">
          <Button variant="outline" className="w-fit" render={<Link href={hrefWithQuery("/decks", filters)} />}>
            {t("back")}
          </Button>
          <h1 className="font-heading text-xl font-medium">{deck.name}</h1>
          <p className="text-sm text-muted-foreground">
            {deck.games
              ? `${t("record", { wins: deck.wins, losses: deck.losses })} · ${rate(deck.win_rate)}`
              : t("noGames")}
          </p>
        </div>
        <Button variant="outline" onClick={openEdit}>
          {t("edit")}
        </Button>
      </div>
      {deck.opponents.length ? (
        <div>
          <h2 className="text-sm font-medium">{t("opponents")}</h2>
          <ul className="mt-1 text-sm text-muted-foreground">
            {deck.opponents.map((row) => (
              <li key={row.deck || "unknown"}>
                {deckLabel(row.deck, names, stats("unknown"))} · {t("record", { wins: row.wins, losses: row.losses })}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-muted-foreground">
            <tr>
              <th className="py-1 pr-3">{t("card")}</th>
              <th className="py-1 pr-3">{t("inList")}</th>
              <th className="py-1 pr-3">{t("appeared")}</th>
              <th className="py-1 pr-3">{t("whenSeen")}</th>
              <th className="py-1 pr-3">{t("whenHidden")}</th>
              <th className="py-1">{t("copies")}</th>
            </tr>
          </thead>
          <tbody>
            {deck.card_stats.map((card) => (
              <tr key={card.name} className="border-t border-input">
                <td className="py-1 pr-3">{card.name}</td>
                <td className="py-1 pr-3">{card.count}</td>
                <td className="py-1 pr-3">{card.matches}</td>
                <td className="py-1 pr-3">{rate(card.win_rate_seen)}</td>
                <td className="py-1 pr-3">{rate(card.win_rate_hidden)}</td>
                <td className="py-1">{card.average_copies == null ? "—" : card.average_copies.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Dialog open={editing} onOpenChange={setEditing}>
        <DialogContent className="overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{t("edit")}</DialogTitle>
          </DialogHeader>
          <form
            className="flex flex-col gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              save.mutate();
            }}
          >
            <label className="grid gap-1 text-xs text-muted-foreground">
              <select
                className="h-8 rounded-lg border border-input bg-transparent px-2 text-sm text-foreground"
                value={slug}
                onChange={(event) => setSlug(event.target.value)}
              >
                {options.some((item) => item.slug === slug) || !slug ? null : <option value={slug}>{slug}</option>}
                {options.map((item) => (
                  <option key={item.slug} value={item.slug}>
                    {item.name}
                  </option>
                ))}
              </select>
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
            <label className="grid gap-1 text-xs text-muted-foreground">
              {t("list")}
              <textarea
                value={text}
                onChange={(event) => setText(event.target.value)}
                rows={12}
                className="rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-xs"
              />
            </label>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => archive.mutate()}
                disabled={archive.isPending}
              >
                {t("archive")}
              </Button>
              <Button type="submit" disabled={save.isPending || !text.trim() || (variant ? !name.trim() : !options.some((item) => item.slug === slug))}>
                {t("save")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  );
}
