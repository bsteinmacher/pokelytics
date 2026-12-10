"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { ArtPicker } from "@/components/art/deck-art";
import { DeckBars } from "@/components/stats/deck-bars";
import { mergeDecks } from "@/components/stats/merge-decks";
import { DeckLine, SortableHead, sorted, useColumnSort } from "@/components/stats/table-primitives";
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { deckLabel, record } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

/** Player decks overview with win-rate bars and sortable deck list table. */
export function DecksPage() {
  const t = useTranslations("stats");
  const { setCode, mode, ready, query } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const stats = useQuery({
    queryKey: ["decks", setCode, mode],
    queryFn: () => api.decks(setCode, mode),
    enabled: ready,
  });
  const saved = useQuery({
    queryKey: ["my-decks", setCode, mode],
    queryFn: () => api.myDecks(setCode, mode),
    enabled: ready,
  });
  const archetypes = useQuery({ queryKey: ["archetypes", ""], queryFn: () => api.archetypes("") });
  const rows = mergeDecks(stats.data ?? [], saved.data ?? [], archetypes.data ?? [], names, t("unknown"));
  const [sort, toggle] = useColumnSort();
  const listed = sorted(rows, sort, (row) =>
    sort?.key === "games" ? row.games : sort?.key === "winRate" ? row.winRate : row.name,
  );
  const played = rows.filter((row) => row.games > 0);
  const label = (key: string) => rows.find((row) => row.key === key)?.name || deckLabel(key, names, t("unknown"));
  const [picked, setPicked] = useState<string | null>(null);

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("decksTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("decksHint")}</p>
      </header>
      {played.length > 0 ? (
        <DeckBars
          rows={played.map((row) => ({
            deck: row.key,
            art: row.slug,
            games: row.games,
            wins: row.wins,
            losses: row.losses,
            win_rate: row.winRate,
          }))}
          label={label}
          onPick={(key) => setPicked(rows.find((row) => row.key === key)?.slug ?? key)}
        />
      ) : null}
      <ArtPicker artKey={picked} open={picked != null} onOpenChange={(open) => { if (!open) setPicked(null); }} />
      <Table>
        <TableHeader>
          <TableRow>
            <SortableHead label={t("deck")} indent onClick={() => toggle("deck")} />
            <SortableHead label={t("games")} onClick={() => toggle("games")} />
            <SortableHead label={t("winRate")} onClick={() => toggle("winRate")} />
          </TableRow>
        </TableHeader>
        <TableBody>
          {!ready || stats.isLoading ? null : rows.length === 0 ? (
            <TableRow>
              <TableCell colSpan={3} className="text-muted-foreground">{t("empty")}</TableCell>
            </TableRow>
          ) : listed.map((row) => (
            <TableRow key={row.key}>
              <TableCell>
                <DeckLine icons={row.icons}>
                  {row.deckId ? (
                    <Link href={hrefWithQuery(`/decks/${row.deckId}`, query)} className="hover:underline">
                      {row.name}
                    </Link>
                  ) : (
                    <span>{row.name}</span>
                  )}
                </DeckLine>
              </TableCell>
              <TableCell className="tabular-nums">{row.games}</TableCell>
              <TableCell className="tabular-nums">
                {row.games === 0 ? "0% (0-0)" : record(row.winRate, row.wins, row.losses)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </section>
  );
}
