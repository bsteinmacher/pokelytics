import assert from "node:assert/strict";
import test from "node:test";
import type { DeckStat, MyDeck } from "../../lib/api.ts";
import { mergeDecks, spriteNames } from "./merge-decks.ts";

function savedDeck(
  overrides: Pick<MyDeck, "id" | "name" | "archetype" | "games" | "wins" | "losses" | "win_rate">,
): MyDeck {
  return { created_at: "", archived: false, cards: 60, ...overrides };
}

test("spriteNames parses comma-separated icons and ignores blanks", () => {
  assert.deepEqual(spriteNames("gardevoir, flutter-mane, "), ["gardevoir", "flutter-mane"]);
  assert.deepEqual(spriteNames(null), []);
});

test("mergeDecks matches saved list to stats and preserves unplayed saved lists", () => {
  const stats: DeckStat[] = [
    { deck: "charizard-pidgeot", games: 10, wins: 7, losses: 3, win_rate: 0.7 },
    { deck: "unknown", games: 2, wins: 1, losses: 1, win_rate: 0.5 },
  ];
  const saved: MyDeck[] = [
    savedDeck({ id: 1, name: "Charizard ex", archetype: "charizard-pidgeot", games: 10, wins: 7, losses: 3, win_rate: 0.7 }),
    savedDeck({ id: 2, name: "Dragapult Dusknoir", archetype: "dragapult-dusknoir", games: 0, wins: 0, losses: 0, win_rate: null }),
  ];
  const archetypes = [
    { slug: "charizard-pidgeot", name: "Charizard Pidgeot", icons: "charizard, pidgeot" },
    { slug: "dragapult-dusknoir", name: "Dragapult Dusknoir", icons: "dragapult, dusknoir" },
  ];
  const names = new Map([["charizard-pidgeot", "Charizard Pidgeot"]]);

  const merged = mergeDecks(stats, saved, archetypes, names, "Unknown");
  assert.equal(merged.length, 3);
  assert.deepEqual(
    merged.map((row) => ({ key: row.key, deckId: row.deckId, games: row.games, icons: row.icons })),
    [
      { key: "charizard-pidgeot", deckId: 1, games: 10, icons: ["charizard", "pidgeot"] },
      { key: "unknown", deckId: null, games: 2, icons: [] },
      { key: "saved-2", deckId: 2, games: 0, icons: ["dragapult", "dusknoir"] },
    ],
  );
});

test("mergeDecks splits multiple saved variants of the same archetype and keeps leftover games", () => {
  const stats: DeckStat[] = [
    { deck: "gardevoir", games: 12, wins: 8, losses: 4, win_rate: 8 / 12 },
  ];
  const saved: MyDeck[] = [
    savedDeck({ id: 10, name: "Gardevoir A", archetype: "gardevoir", games: 6, wins: 5, losses: 1, win_rate: 5 / 6 }),
    savedDeck({ id: 11, name: "Gardevoir B", archetype: "gardevoir", games: 4, wins: 2, losses: 2, win_rate: 0.5 }),
  ];
  const archetypes = [{ slug: "gardevoir", name: "Gardevoir", icons: "gardevoir" }];
  const names = new Map([["gardevoir", "Gardevoir"]]);

  const merged = mergeDecks(stats, saved, archetypes, names, "Unknown");
  assert.equal(merged.length, 3);
  assert.equal(merged[0].name, "Gardevoir A");
  assert.equal(merged[1].name, "Gardevoir B");
  assert.deepEqual(merged[2], {
    key: "gardevoir",
    slug: "gardevoir",
    name: "Gardevoir",
    games: 2,
    wins: 1,
    losses: 1,
    winRate: 0.5,
    deckId: null,
    icons: ["gardevoir"],
  });
});
