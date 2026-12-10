"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { DeckLine, SortableHead, sorted, useColumnSort, useIcons } from "@/components/stats/table-primitives";
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { deckLabel, record } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

/** Pairwise player-deck vs opponent-deck matchup table. */
export function MatchupsPage() {
  const t = useTranslations("stats");
  const { setCode, mode, ready } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const icons = useIcons();
  const query = useQuery({
    queryKey: ["matchups", setCode, mode],
    queryFn: () => api.matchups(setCode, mode),
    enabled: ready,
  });
  const common = useTranslations("common");
  const [sort, toggle] = useColumnSort();
  const label = (slug: string) => deckLabel(slug, names, t("unknown"));
  const rows = sorted(query.data ?? [], sort, (row) => {
    if (sort?.key === "yourDeck") return label(row.player_deck);
    if (sort?.key === "opponentDeck") return label(row.opponent_deck);
    return row.win_rate;
  });

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("matchupsTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("matchupsHint")}</p>
      </header>
      {!ready || query.isLoading ? (
        <p className="text-sm text-muted-foreground">{common("loading")}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <SortableHead label={t("yourDeck")} indent onClick={() => toggle("yourDeck")} />
              <SortableHead label={t("opponentDeck")} indent onClick={() => toggle("opponentDeck")} />
              <SortableHead label={t("winRate")} onClick={() => toggle("winRate")} />
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={`${row.player_deck}-${row.opponent_deck}`}>
                <TableCell><DeckLine icons={icons(row.player_deck)}>{label(row.player_deck)}</DeckLine></TableCell>
                <TableCell><DeckLine icons={icons(row.opponent_deck)}>{label(row.opponent_deck)}</DeckLine></TableCell>
                <TableCell className="tabular-nums">{record(row.win_rate, row.wins, row.losses)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </section>
  );
}
