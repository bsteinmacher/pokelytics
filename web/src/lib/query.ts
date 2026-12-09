import type { QueryClient } from "@tanstack/react-query";

const MATCH_QUERY_KEYS = [
  ["home"],
  ["matches"],
  ["runs"],
  ["summary"],
  ["decks"],
  ["matchups"],
  ["opponents"],
] as const;

/** Invalidate all queries derived from matches and runs after a mutation. */
export function invalidateMatchQueries(client: QueryClient) {
  for (const queryKey of MATCH_QUERY_KEYS) {
    void client.invalidateQueries({ queryKey });
  }
}
