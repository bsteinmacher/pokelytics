"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { ArtImage, ArtPicker } from "@/components/art/deck-art";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type DeckStat, type MyDeck } from "@/lib/api";
import { deckLabel, percent, record } from "@/lib/format";
import { hrefWithQuery, useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

const SPRITE = "https://r2.limitlesstcg.net/pokemon/gen9/";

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
  const listed = sorted(rows, sort, (row) => (sort?.key === "games" ? row.games : sort?.key === "winRate" ? row.winRate : row.name));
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

function NamedTable({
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

function DeckLine({ icons, children }: { icons: string[]; children: React.ReactNode }) {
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

function SortableHead({ label, onClick, indent = false }: { label: string; onClick: () => void; indent?: boolean }) {
  return (
    <TableHead className={indent ? "pl-20" : undefined}>
      <button type="button" className="text-left hover:underline" onClick={onClick}>
        {label}
      </button>
    </TableHead>
  );
}

type ColumnSort = { key: string; direction: "asc" | "desc" };

function useColumnSort(): [ColumnSort | null, (key: string) => void] {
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

function sorted<T>(rows: T[], sort: ColumnSort | null, value: (row: T) => string | number | null): T[] {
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

function useIcons() {
  const archetypes = useQuery({ queryKey: ["archetypes", ""], queryFn: () => api.archetypes("") });
  const map = new Map<string, string[]>();
  for (const item of archetypes.data ?? []) {
    const names = spriteNames(item.icons);
    if (!map.has(item.slug) || names.length > 0) map.set(item.slug, names);
  }
  return (slug: string) => map.get(slug) ?? [];
}

type ListedDeck = {
  key: string;
  slug: string;
  name: string;
  games: number;
  wins: number;
  losses: number;
  winRate: number | null;
  deckId: number | null;
  icons: string[];
};

function mergeDecks(
  stats: DeckStat[],
  saved: MyDeck[],
  archetypes: { slug: string; name: string; icons?: string | null }[],
  names: Map<string, string>,
  unknown: string,
): ListedDeck[] {
  const bySlug = new Map(archetypes.map((item) => [item.slug, item]));
  const copies = new Map<string, number>();
  for (const deck of saved) {
    if (!deck.archetype) continue;
    copies.set(deck.archetype, (copies.get(deck.archetype) ?? 0) + 1);
  }
  const split = new Set([...copies].filter(([, count]) => count > 1).map(([slug]) => slug));
  const used = new Set<number>();
  const rows: ListedDeck[] = [];
  for (const row of stats) {
    if (split.has(row.deck)) {
      const lists = saved
        .filter((deck) => deck.archetype === row.deck)
        .sort((a, b) => b.games - a.games || a.name.localeCompare(b.name));
      const coveredGames = lists.reduce((sum, deck) => sum + deck.games, 0);
      const coveredWins = lists.reduce((sum, deck) => sum + deck.wins, 0);
      for (const deck of lists) {
        used.add(deck.id);
        rows.push(savedRow(deck, bySlug));
      }
      const leftoverGames = row.games - coveredGames;
      if (leftoverGames > 0) {
        const wins = Math.max(0, row.wins - coveredWins);
        rows.push({
          key: row.deck,
          slug: row.deck,
          name: deckLabel(row.deck, names, unknown),
          games: leftoverGames,
          wins,
          losses: leftoverGames - wins,
          winRate: wins / leftoverGames,
          deckId: null,
          icons: spriteNames(bySlug.get(row.deck)?.icons),
        });
      }
      continue;
    }
    const name = deckLabel(row.deck, names, unknown);
    const match = saved.find((deck) => !used.has(deck.id) && sameDeck(deck, row.deck, name, bySlug));
    if (match) used.add(match.id);
    rows.push({
      key: row.deck,
      slug: row.deck,
      name: match?.name || name,
      games: row.games,
      wins: row.wins,
      losses: row.losses,
      winRate: row.win_rate,
      deckId: match?.id ?? null,
      icons: spriteNames(bySlug.get(match?.archetype || row.deck)?.icons || bySlug.get(row.deck)?.icons),
    });
  }
  for (const deck of saved) {
    if (used.has(deck.id)) continue;
    rows.push(savedRow(deck, bySlug));
  }
  return rows;
}

function savedRow(
  deck: MyDeck,
  archetypes: Map<string, { slug: string; name: string; icons?: string | null }>,
): ListedDeck {
  const known = archetypes.get(deck.archetype || "") || [...archetypes.values()].find((item) => loose(item.name) === loose(deck.name));
  return {
    key: `saved-${deck.id}`,
    slug: deck.archetype || deck.name,
    name: deck.name,
    games: deck.games,
    wins: deck.wins,
    losses: deck.losses,
    winRate: deck.win_rate,
    deckId: deck.id,
    icons: spriteNames(known?.icons),
  };
}

function sameDeck(
  deck: MyDeck,
  slug: string,
  label: string,
  archetypes: Map<string, { name: string }>,
) {
  if (deck.archetype && deck.archetype === slug) return true;
  return loose(deck.name) === loose(label) || loose(deck.name) === loose(archetypes.get(slug)?.name || "");
}

function loose(value: string) {
  return value.toLowerCase().replace(/\bex\b/g, "").replace(/[^a-z0-9]+/g, " ").trim();
}

function spriteNames(icons: string | null | undefined) {
  return (icons || "").split(",").map((item) => item.trim()).filter(Boolean);
}

function DeckBars({
  rows,
  label,
  onPick,
}: {
  rows: (DeckStat & { art: string })[];
  label: (slug: string) => string;
  onPick: (deck: string) => void;
}) {
  return (
    <div className="flex h-64 items-end gap-3">
      {rows.map((row) => {
        const rate = percent(row.win_rate) ?? 0;
        return (
          <button
            key={row.deck}
            type="button"
            className="flex h-full min-w-0 flex-1 flex-col justify-end gap-1"
            onClick={() => onPick(row.deck)}
          >
            <span className="text-center text-[11px] tabular-nums text-muted-foreground">
              {record(row.win_rate, row.wins, row.losses)}
            </span>
            <span
              className={row.games < 5 ? "relative block w-full overflow-hidden rounded-md bg-muted opacity-45 ring-1 ring-foreground/15" : "relative block w-full overflow-hidden rounded-md bg-muted ring-1 ring-foreground/15 hover:ring-foreground/40"}
              style={{ height: `${Math.max(rate, 8)}%` }}
            >
              <ArtImage artKey={row.art} className="absolute inset-0 h-full w-full" />
              <span className="absolute inset-0 bg-gradient-to-b from-transparent via-card/20 to-card" />
            </span>
            <span className="truncate text-center text-xs">{label(row.deck)}</span>
          </button>
        );
      })}
    </div>
  );
}

