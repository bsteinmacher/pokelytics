const REASONS = ["concede", "no_bench", "timeout", "deck_out", "prize_out", "unknown"] as const;

export function isReason(value: string): value is (typeof REASONS)[number] {
  return (REASONS as readonly string[]).includes(value);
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
