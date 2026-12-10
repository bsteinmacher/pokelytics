"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { spriteNames } from "@/components/stats/merge-decks";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type DeckStat } from "@/lib/api";
import { record } from "@/lib/format";

const SPRITE = "https://r2.limitlesstcg.net/pokemon/gen9/";

export type ColumnSort = { key: string; direction: "asc" | "desc" };

/** Track active sort column and toggle asc/desc direction. */
export function useColumnSort(): [ColumnSort | null, (key: string) => void] {
  const [sort, setSort] = useState<ColumnSort | null>(null);
  function toggle(key: string) {
    setSort((current) =>
      current?.key === key
        ? { key, direction: current.direction === "desc" ? "asc" : "desc" }
        : { key, direction: "desc" },
    );
  }
  return [sort, toggle];
}

/** Sort rows by a projected string or numeric key. */
export function sorted<T>(rows: T[], sort: ColumnSort | null, value: (row: T) => string | number | null): T[] {
  if (!sort) return rows;
  const direction = sort.direction;
  return [...rows].sort((a, b) => {
    const left = value(a);
    const right = value(b);
    if (typeof left === "string" || typeof right === "string") {
      const order = String(left ?? "").localeCompare(String(right ?? ""), undefined, { sensitivity: "base" });
      return direction === "desc" ? -order : order;
    }
    if (left == null && right == null) return 0;
    if (left == null) return 1;
    if (right == null) return -1;
    return direction === "desc" ? right - left : left - right;
  });
}

/** Lookup helper returning Pokemon sprite slugs for an archetype slug. */
export function useIcons() {
  const archetypes = useQuery({ queryKey: ["archetypes", ""], queryFn: () => api.archetypes("") });
  const map = new Map<string, string[]>();
  for (const item of archetypes.data ?? []) {
    const names = spriteNames(item.icons);
    if (!map.has(item.slug) || names.length > 0) map.set(item.slug, names);
  }
  return (slug: string) => map.get(slug) ?? [];
}

/** Deck label paired with up to two Pokemon sprites. */
export function DeckLine({ icons, children }: { icons: string[]; children: ReactNode }) {
  return (
    <span className="flex items-center gap-4">
      <DeckSprites icons={icons} />
      <span className="min-w-0">{children}</span>
    </span>
  );
}

function DeckSprites({ icons }: { icons: string[] }) {
  return (
    <span className="inline-flex h-7 w-14 shrink-0 items-center justify-end">
      {icons.slice(0, 2).map((name) => (
        <img key={name} src={`${SPRITE}${name}.png`} alt="" className="size-7 object-contain" />
      ))}
    </span>
  );
}

/** Clickable table header cell for sortable columns. */
export function SortableHead({
  label,
  onClick,
  indent = false,
}: {
  label: string;
  onClick: () => void;
  indent?: boolean;
}) {
  return (
    <TableHead className={indent ? "pl-20" : undefined}>
      <button type="button" className="text-left hover:underline" onClick={onClick}>
        {label}
      </button>
    </TableHead>
  );
}

/** Reusable sortable 3-column stats table for deck/opponent win rates. */
export function NamedTable({
  rows,
  empty,
  loading,
  nameHead,
  name,
  icons,
  onSort,
}: {
  rows: DeckStat[];
  empty: string;
  loading: boolean;
  nameHead: string;
  name: (row: DeckStat) => string;
  icons: (row: DeckStat) => string[];
  onSort: (key: string) => void;
}) {
  const t = useTranslations("stats");
  const common = useTranslations("common");
  if (loading) return <p className="text-sm text-muted-foreground">{common("loading")}</p>;
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">{empty}</p>;
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <SortableHead label={nameHead} indent onClick={() => onSort("deck")} />
          <SortableHead label={t("games")} onClick={() => onSort("games")} />
          <SortableHead label={t("winRate")} onClick={() => onSort("winRate")} />
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.deck}>
            <TableCell><DeckLine icons={icons(row)}>{name(row)}</DeckLine></TableCell>
            <TableCell className="tabular-nums">{row.games}</TableCell>
            <TableCell className="tabular-nums">{record(row.win_rate, row.wins, row.losses)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
