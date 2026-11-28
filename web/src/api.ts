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

export type Summary = {
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  went_first_games: number;
  went_first_win_rate: number | null;
  went_second_games: number;
  went_second_win_rate: number | null;
  streak: { result: "win" | "loss" | null; count: number };
};

export type DeckStat = {
  deck: string;
  games: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  meta_share?: number | null;
};

export type Matchup = {
  player_deck: string;
  opponent_deck: string;
  games: number;
  wins: number;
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
  player_deck: string | null;
  opponent_deck: string | null;
  client_errors: number;
  battle_log?: string;
  client_log?: string;
};

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${response.status} ${path}`);
  return response.json() as Promise<T>;
}

export function query(setCode: string, mode: string) {
  const params = new URLSearchParams();
  if (setCode) params.set("set", setCode);
  if (mode) params.set("mode", mode);
  const text = params.toString();
  return text ? `?${text}` : "";
}

export const api = {
  sets: () => get<CardSet[]>("/api/sets"),
  archetypes: (setCode: string) => get<Archetype[]>(`/api/archetypes?set=${encodeURIComponent(setCode)}`),
  summary: (setCode: string, mode: string) => get<Summary>(`/api/summary${query(setCode, mode)}`),
  decks: (setCode: string, mode: string) => get<DeckStat[]>(`/api/decks${query(setCode, mode)}`),
  matchups: (setCode: string, mode: string) => get<Matchup[]>(`/api/matchups${query(setCode, mode)}`),
  opponents: (setCode: string, mode: string) => get<DeckStat[]>(`/api/opponents${query(setCode, mode)}`),
  matches: (setCode: string, mode: string) => get<Match[]>(`/api/matches${query(setCode, mode)}`),
  match: (id: number) => get<Match>(`/api/matches/${id}`),
  importLogs: () => fetch("/api/import", { method: "POST" }).then((response) => response.json()),
  updateMatch: (id: number, body: { player_deck?: string; opponent_deck?: string; mode?: string }) =>
    fetch(`/api/matches/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((response) => response.json() as Promise<Match>),
};
