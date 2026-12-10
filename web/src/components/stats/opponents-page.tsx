"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { NamedTable, sorted, useColumnSort, useIcons } from "@/components/stats/table-primitives";
import { api } from "@/lib/api";
import { deckLabel } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

/** Opponent archetypes win-rate table. */
export function OpponentsPage() {
  const t = useTranslations("stats");
  const { setCode, mode, ready } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const icons = useIcons();
  const query = useQuery({
    queryKey: ["opponents", setCode, mode],
    queryFn: () => api.opponents(setCode, mode),
    enabled: ready,
  });
  const [sort, toggle] = useColumnSort();
  const rows = sorted(query.data ?? [], sort, (row) =>
    sort?.key === "games" ? row.games : sort?.key === "winRate" ? row.win_rate : deckLabel(row.deck, names, t("unknown")),
  );

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("opponentsTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("opponentsHint")}</p>
      </header>
      <NamedTable
        rows={rows}
        empty={t("empty")}
        loading={!ready || query.isLoading}
        nameHead={t("deck")}
        name={(row) => deckLabel(row.deck, names, t("unknown"))}
        icons={(row) => icons(row.deck)}
        onSort={toggle}
      />
    </section>
  );
}
