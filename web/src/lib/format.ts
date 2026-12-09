const REASONS = ["concede", "no_bench", "timeout", "deck_out", "prize_out", "unknown"] as const;

export const GAME_MODES = ["ranked", "prerelease", "casual"] as const;
export const FILTER_MODES = ["all", ...GAME_MODES] as const;
export const ENDINGS = ["concede", "no_bench", "timeout", "deck_out", "prize_out"] as const;

export type EndingMessage =
  | "endingWin.concede"
  | "endingWin.no_bench"
  | "endingWin.timeout"
  | "endingWin.deck_out"
  | "endingWin.prize_out"
  | "endingLoss.concede"
  | "endingLoss.no_bench"
  | "endingLoss.timeout"
  | "endingLoss.deck_out"
  | "endingLoss.prize_out";

export function endingMessage(reason: string, result: string): EndingMessage | null {
  if (!(ENDINGS as readonly string[]).includes(reason)) return null;
  const side = result === "loss" ? "endingLoss" : "endingWin";
  return `${side}.${reason}` as EndingMessage;
}

export function isReason(value: string): value is (typeof REASONS)[number] {
  return (REASONS as readonly string[]).includes(value);
}

/** Return cleaned non-empty value, or fallback when empty or "unknown". */
export function named(value: string | null | undefined, fallback: string) {
  const cleaned = (value || "").trim();
  if (!cleaned || cleaned === "unknown") return fallback;
  return cleaned;
}

/** Resolve localized match ending label from reason and result. */
export function formatEnding(
  reason: string | null | undefined,
  result: string,
  historyT: (key: EndingMessage) => string,
  commonT: (key: `reason.${(typeof REASONS)[number]}`) => string,
): string | null {
  if (!reason) return null;
  const sided = endingMessage(reason, result);
  if (sided) return historyT(sided);
  return isReason(reason) ? commonT(`reason.${reason}`) : reason;
}

export function deckLabel(
  slug: string | null | undefined,
  names: Map<string, string>,
  unknown: string,
) {
  if (!slug || slug === "unknown") return unknown;
  return names.get(slug) ?? slug;
}

export function percent(rate: number | null) {
  if (rate == null) return null;
  return Math.round(rate * 100);
}

export function record(rate: number | null, wins: number, losses: number) {
  const value = percent(rate);
  if (value == null) return "—";
  return `${value}% (${wins}-${losses})`;
}

export function relativeTime(iso: string, locale: string, now = Date.now()) {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return iso;
  const diffSeconds = Math.round((then - now) / 1000);
  const abs = Math.abs(diffSeconds);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  if (abs < 60) return rtf.format(diffSeconds, "second");
  if (abs < 3600) return rtf.format(Math.round(diffSeconds / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diffSeconds / 3600), "hour");
  if (abs < 86400 * 30) return rtf.format(Math.round(diffSeconds / 86400), "day");
  return rtf.format(Math.round(diffSeconds / (86400 * 30)), "month");
}
