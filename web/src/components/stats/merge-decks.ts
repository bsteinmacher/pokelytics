import type { DeckStat, MyDeck } from "../../lib/api.ts";
import { deckLabel } from "../../lib/format.ts";

export type ListedDeck = {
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

export type ArchetypeEntry = { slug: string; name: string; icons?: string | null };

/** Parse comma-separated sprite names from an archetype icon string. */
export function spriteNames(icons: string | null | undefined) {
  return (icons || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

/** Merge aggregated deck stats with user-saved deck lists and archetype metadata. */
export function mergeDecks(
  stats: DeckStat[],
  saved: MyDeck[],
  archetypes: ArchetypeEntry[],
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

function savedRow(deck: MyDeck, archetypes: Map<string, ArchetypeEntry>): ListedDeck {
  const known =
    archetypes.get(deck.archetype || "") ||
    [...archetypes.values()].find((item) => loose(item.name) === loose(deck.name));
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
