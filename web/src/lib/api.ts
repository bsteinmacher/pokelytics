export type CardSet = {
  code: string;
  name: string;
  released_at: string;
  limitless_code: string | null;
};

export type Archetype = {
  slug: string;
  name: string;
  share: number | null;
  win_rate: number | null;
  count: number | null;
};

export type DeckStat = {
  deck: string;
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  meta_share?: number | null;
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
  won_coin: boolean;
  went_first: boolean;
  player_mulligans: number;
  opponent_mulligans: number;
  turns: number;
  player_prizes: number;
  opponent_prizes: number;
  mode: string;
  set_code: string | null;
  detected_set: string | null;
  prerelease_set: string | null;
  prerelease_deck: string | null;
  player_deck: string | null;
  opponent_deck: string | null;
  player_deck_override: string | null;
  opponent_deck_override: string | null;
  player_deck_guess: string | null;
  opponent_deck_guess: string | null;
  client_errors: number;
  battle_log?: string;
  client_log?: string;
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
  prerelease_deck?: string;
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

export const api = {
  sets: () => get<CardSet[]>("/api/sets"),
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
    get<PrereleaseDeck[]>(`/api/prerelease/${encodeURIComponent(setCode)}/decks`),
  savePrereleaseDecks: (setCode: string, names: string[]) =>
    fetch(`/api/prerelease/${encodeURIComponent(setCode)}/decks`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ names }),
    }).then((response) => {
      if (!response.ok) throw new Error("save failed");
      return response.json() as Promise<PrereleaseDeck[]>;
    }),
  importLogs: () =>
    fetch("/api/import", { method: "POST" }).then((response) => {
      if (!response.ok) throw new Error("import failed");
      return response.json() as Promise<{ imported: number }>;
    }),
  updateMatch: (id: number, body: MatchUpdate) =>
    fetch(`/api/matches/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((response) => {
      if (!response.ok) throw new Error("save failed");
      return response.json() as Promise<Match>;
    }),
};
