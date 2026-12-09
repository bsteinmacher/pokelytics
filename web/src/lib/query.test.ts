import assert from "node:assert/strict";
import test from "node:test";
import type { QueryClient } from "@tanstack/react-query";
import { invalidateMatchQueries } from "./query.ts";

test("invalidateMatchQueries invalidates all match-derived query keys including home", () => {
  const invalidated: string[][] = [];
  const fakeClient = {
    invalidateQueries({ queryKey }: { queryKey: string[] }) {
      invalidated.push(queryKey);
      return Promise.resolve();
    },
  } as unknown as QueryClient;

  invalidateMatchQueries(fakeClient);

  assert.deepEqual(invalidated, [
    ["home"],
    ["matches"],
    ["runs"],
    ["summary"],
    ["decks"],
    ["matchups"],
    ["opponents"],
  ]);
});
