export const LADDER = [
  ["nest", "togepi"],
  ["nest", "chingling"],
  ["nest", "riolu"],
  ["quick", "pikachu"],
  ["quick", "diglett"],
  ["quick", "cutiefly"],
  ["quick", "snom"],
  ["poke", "gyarados"],
  ["poke", "gholdengo"],
  ["poke", "houndoom"],
  ["poke", "galvantula"],
  ["great", "gardevoir"],
  ["great", "greninja"],
  ["great", "corviknight"],
  ["great", "tyranitar"],
  ["ultra", "mewtwo"],
  ["ultra", "giratina"],
  ["ultra", "ogerpon"],
  ["ultra", "eternatus"],
  ["master", "master"],
] as const;

export const LEAGUES = ["nest", "quick", "poke", "great", "ultra", "master"] as const;

export type League = (typeof LEAGUES)[number];

export const LEAGUE_COLOR: Record<League, string> = {
  nest: "var(--league-nest)",
  quick: "var(--league-quick)",
  poke: "var(--league-poke)",
  great: "var(--league-great)",
  ultra: "var(--league-ultra)",
  master: "var(--league-master)",
};

export function tiersFor(league: string) {
  return LADDER.filter((item) => item[0] === league).map((item) => item[1]);
}

export function tierLabel(tier: string) {
  return tier.charAt(0).toUpperCase() + tier.slice(1);
}
