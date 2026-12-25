export type CardSet = {
  code: string;
  name: string;
  released_at: string;
  limitless_code: string | null;
};

export type CardPrint = {
  set_code: string;
  number: string;
  name: string;
  rarity: string;
};

export type RankEntry = {
  id: number;
  recorded_at: string;
  league: string;
  tier: string;
  points: number | null;
};

export type HomeView = {
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  modes: HomeMode[];
  activity: { day: string; games: number; wins: number; losses: number }[];
  rank: RankEntry | null;
  rank_history: RankEntry[];
};

export type Archetype = {
  slug: string;
  name: string;
  share: number | null;
  win_rate: number | null;
  count: number | null;
  icons?: string | null;
};

export type DeckStat = {
  deck: string;
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  meta_share?: number | null;
};

export type HomeMode = {
  mode: string;
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  streak: { result: "win" | "loss" | null; count: number };
  most_played: DeckStat | null;
  best_deck: DeckStat | null;
  worst_deck: DeckStat | null;
};

export type Summary = {
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  went_first_games: number;
  went_first_wins: number;
  went_first_losses: number;
  went_first_win_rate: number | null;
  went_second_games: number;
  went_second_wins: number;
  went_second_losses: number;
  went_second_win_rate: number | null;
  streak: { result: "win" | "loss" | null; count: number };
  top_decks: DeckStat[];
  most_played: DeckStat | null;
  best_deck: DeckStat | null;
  worst_deck: DeckStat | null;
  most_faced: DeckStat | null;
  avg_prizes_taken: number | null;
  avg_prizes_given: number | null;
  results: ("win" | "loss")[];
  recent: { id: number; result: "win" | "loss"; opponent_deck: string | null }[];
};

export type SideBrief = {
  name: string;
  prizes: number | null;
  knockouts: number | null;
  damage: number | null;
};

export type Side = SideBrief & {
  deck: string | null;
  biggest_hit: { pokemon: string; attack: string; damage: number } | null;
  attacks: number | null;
  trainers: number | null;
  energies: number | null;
  mulligans: number | null;
  turns: number | null;
  pokemon: string[];
};

export type Matchup = {
  player_deck: string;
  opponent_deck: string;
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
};

export type Match = {
  id: number;
  played_at: string;
  opponent: string;
  result: "win" | "loss";
  reason: string;
  won_coin: boolean | null;
  went_first: boolean | null;
  coin_call: "heads" | "tails" | null;
  coin_choice: { side: "player" | "opponent"; call: "heads" | "tails" } | null;
  player_mulligans: number;
  opponent_mulligans: number;
  turns: number;
  player_prizes: number;
  opponent_prizes: number;
  mode: string;
  set_code: string | null;
  detected_set: string | null;
  prerelease_set: string | null;
  run_id: number | null;
  manual: boolean;
  player_deck: string | null;
  opponent_deck: string | null;
  player_deck_override: string | null;
  opponent_deck_override: string | null;
  player_deck_guess: string | null;
  opponent_deck_guess: string | null;
  client_errors: number;
  prize_total: number;
  rank_delta: number | null;
  rank_shared: number | null;
  my_deck_id: number | null;
  my_deck_override: number | null;
  my_deck_name: string | null;
  brief: { player: SideBrief; opponent: SideBrief };
  opponent_list?: {
    cards: { name: string; copies: number; seen: boolean }[];
    extra: string[];
  } | null;
  sides?: {
    player: Side;
    opponent: Side;
    first_knockout: { by: string; pokemon: string } | null;
    coin_call: "heads" | "tails" | null;
  };
  battle_log?: string;
  client_log?: string;
};

export type MyDeck = {
  id: number;
  name: string;
  archetype: string | null;
  created_at: string;
  archived: boolean;
  cards: number;
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
};

export type MyDeckCard = {
  section: string;
  count: number;
  name: string;
  set_code: string;
  number: string;
};

export type MyDeckCardStat = {
  name: string;
  section: string;
  count: number;
  matches: number;
  win_rate_seen: number | null;
  win_rate_hidden: number | null;
  average_copies: number | null;
};

export type MyDeckDetail = {
  id: number;
  name: string;
  archetype: string | null;
  created_at: string;
  archived: boolean;
  total: number;
  stated?: number | null;
  warning?: string | null;
  cards: MyDeckCard[];
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  opponents: { deck: string; wins: number; losses: number }[];
  card_stats: MyDeckCardStat[];
};

export type PrereleaseDeck = {
  slot: number;
  name: string;
};

export type MatchUpdate = {
  player_deck?: string;
  opponent_deck?: string;
  mode?: string;
  prerelease_set?: string;
  run_id?: number | null;
  won_coin?: boolean | null;
  went_first?: boolean | null;
  coin_call?: string | null;
  coin_caller?: string | null;
  my_deck?: number | null;
  reason?: string;
};

export type ManualMatchInput = {
  played_at?: string;
  result: "win" | "loss";
  opponent?: string;
  mode: string;
  set_code?: string;
  prerelease_set?: string;
  run_id?: number;
  won_coin?: boolean | null;
  went_first?: boolean | null;
  coin_call?: string | null;
  coin_caller?: string | null;
  player_deck?: string;
  opponent_deck?: string;
  reason?: string;
};

export type PrereleaseCard = {
  name: string;
  printed: string;
  count: number;
  section: "pokemon" | "trainer" | "energy" | string;
};

export type PrereleaseList = {
  name: string;
  cards: PrereleaseCard[];
};

export type PrereleaseInfo = {
  available: boolean;
  decks: PrereleaseDeck[];
  lists: PrereleaseList[];
};

export type Run = {
  id: number;
  set_code: string;
  deck_name: string;
  custom: boolean;
  deck_chosen_by: string;
  started_at: string;
  games: number;
  wins: number;
  losses: number;
  matches: Match[];
};

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${response.status} ${path}`);
  return response.json() as Promise<T>;
}

export function statsQuery(setCode: string, mode: string, extra?: Record<string, string>) {
  const params = new URLSearchParams();
  if (setCode && setCode !== "all") params.set("set", setCode);
  if (mode && mode !== "all") params.set("mode", mode);
  for (const [key, value] of Object.entries(extra ?? {})) {
    if (value) params.set(key, value);
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

async function send<T>(path: string, method: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`${response.status} ${path}`);
  return response.json() as Promise<T>;
}

export const api = {
  sets: (prerelease = false) => get<CardSet[]>(`/api/sets${prerelease ? "?prerelease=1" : ""}`),
  archetypes: (setCode: string) =>
    get<Archetype[]>(
      setCode ? `/api/archetypes?set=${encodeURIComponent(setCode)}` : "/api/archetypes",
    ),
  summary: (setCode: string, mode: string, limit?: number) =>
    get<Summary>(
      `/api/summary${statsQuery(setCode, mode, limit ? { limit: String(limit) } : undefined)}`,
    ),
  decks: (setCode: string, mode: string) => get<DeckStat[]>(`/api/decks${statsQuery(setCode, mode)}`),
  matchups: (setCode: string, mode: string) =>
    get<Matchup[]>(`/api/matchups${statsQuery(setCode, mode)}`),
  opponents: (setCode: string, mode: string) =>
    get<DeckStat[]>(`/api/opponents${statsQuery(setCode, mode)}`),
  matches: (setCode: string, mode: string) => get<Match[]>(`/api/matches${statsQuery(setCode, mode)}`),
  match: (id: number) => get<Match>(`/api/matches/${id}`),
  prereleaseDecks: (setCode: string) =>
    get<PrereleaseInfo>(`/api/prerelease/${encodeURIComponent(setCode)}/decks`),
  savePrereleaseDecks: (setCode: string, names: string[], available: boolean) =>
    send<PrereleaseInfo>(`/api/prerelease/${encodeURIComponent(setCode)}/decks`, "PUT", {
      names,
      available,
    }),
  runs: (setCode: string) => get<Run[]>(`/api/prerelease/runs${statsQuery(setCode, "all")}`),
  createRun: (setCode: string, deckName: string) =>
    send<Run>("/api/prerelease/runs", "POST", { set_code: setCode, deck_name: deckName }),
  updateRun: (id: number, deckName: string, custom = false) =>
    send<Run>(`/api/prerelease/runs/${id}`, "PATCH", { deck_name: deckName, custom }),
  createMatch: (body: ManualMatchInput) => send<Match>("/api/matches", "POST", body),
  deleteMatch: (id: number) => send<{ deleted: number }>(`/api/matches/${id}`, "DELETE"),
  importLogs: () => send<{ imported: number }>("/api/import", "POST"),
  artPrints: (key: string) => get<CardPrint[]>(`/api/art/${encodeURIComponent(key)}/prints`),
  chooseArt: (key: string, body: CardPrint) =>
    send<{ file: string }>(`/api/art/${encodeURIComponent(key)}`, "PUT", body),
  home: (setCode: string, mode: string) => get<HomeView>(`/api/home${statsQuery(setCode, mode)}`),
  rank: () => get<RankEntry[]>("/api/rank"),
  saveRank: (body: { league: string; tier: string; points?: number | null }) =>
    send<RankEntry>("/api/rank", "POST", body),
  updateMatch: (id: number, body: MatchUpdate) => send<Match>(`/api/matches/${id}`, "PATCH", body),
  myDecks: (setCode = "all", mode = "all") => get<MyDeck[]>(`/api/my-decks${statsQuery(setCode, mode)}`),
  myDeck: (id: number) => get<MyDeckDetail>(`/api/my-decks/${id}`),
  saveMyDeck: (body: { name: string; text: string }) =>
    send<MyDeckDetail>("/api/my-decks", "POST", body),
  updateMyDeck: (id: number, body: { name?: string; text?: string; archetype?: string | null; archived?: boolean }) =>
    send<MyDeckDetail>(`/api/my-decks/${id}`, "PATCH", body),
  archiveMyDeck: (id: number) =>
    send<MyDeckDetail>(`/api/my-decks/${id}`, "PATCH", { archived: true }),
};
