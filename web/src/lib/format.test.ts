import assert from "node:assert/strict";
import test from "node:test";
import { formatEnding, named } from "./format.ts";

test("formatEnding returns null when reason is empty or missing", () => {
  const historyT = (key: string) => `h:${key}`;
  const commonT = (key: string) => `c:${key}`;

  assert.equal(formatEnding(null, "win", historyT, commonT), null);
  assert.equal(formatEnding(undefined, "loss", historyT, commonT), null);
  assert.equal(formatEnding("", "win", historyT, commonT), null);
});

test("formatEnding maps known endings using result side", () => {
  const historyT = (key: string) => `h:${key}`;
  const commonT = (key: string) => `c:${key}`;

  assert.equal(formatEnding("concede", "win", historyT, commonT), "h:endingWin.concede");
  assert.equal(formatEnding("concede", "loss", historyT, commonT), "h:endingLoss.concede");
  assert.equal(formatEnding("deck_out", "loss", historyT, commonT), "h:endingLoss.deck_out");
});

test("formatEnding falls back to common reason for unknown or custom reasons", () => {
  const historyT = (key: string) => `h:${key}`;
  const commonT = (key: string) => `c:${key}`;

  assert.equal(formatEnding("unknown", "win", historyT, commonT), "c:reason.unknown");
  assert.equal(formatEnding("custom_reason", "win", historyT, commonT), "custom_reason");
});

test("named trims whitespace and falls back on empty or unknown", () => {
  assert.equal(named("  Ash  ", "Opponent"), "Ash");
  assert.equal(named("   ", "Opponent"), "Opponent");
  assert.equal(named("unknown", "Opponent"), "Opponent");
  assert.equal(named(null, "Opponent"), "Opponent");
});
