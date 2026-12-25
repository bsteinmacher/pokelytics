"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ActivityMap } from "@/components/home/activity-map";
import { ArtWash } from "@/components/art/deck-art";
import { RankCard } from "@/components/shared/rank-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Matchup } from "@/lib/api";
import { deckLabel, record } from "@/lib/format";
import { useArchetypeNames } from "@/lib/names";

export function HomePage() {
  const t = useTranslations("home");
  const common = useTranslations("common");
  const names = useArchetypeNames("all", true);
  const query = useQuery({
    queryKey: ["home"],
    queryFn: () => api.home("all", "all"),
  });
  const label = (slug: string | null) => deckLabel(slug, names, common("unknown"));

  if (query.isLoading || !query.data) {
    return <p className="text-sm text-muted-foreground">{common("loading")}</p>;
  }
  const home = query.data;

  return (
    <section className="@container flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("title")}</h1>
      </header>
      <div className="grid items-stretch gap-3 @[1100px]:grid-cols-[minmax(15rem,0.85fr)_minmax(0,1.15fr)_auto]">
        <RankCard rank={home.rank} history={home.rank_history} />
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>{t("record")}</CardTitle>
            <p className="font-heading text-3xl font-medium tabular-nums">
              {record(home.win_rate, home.wins, home.losses)}
            </p>
            <p className="text-sm text-muted-foreground">{t("games", { count: home.games })}</p>
          </CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-3">
            {home.modes.map((item) => (
              <div key={item.mode} className="rounded-lg bg-muted/60 px-3 py-2">
                <div className="text-xs text-muted-foreground">{common(`modes.${item.mode as "ranked"}`)}</div>
                <div className="tabular-nums">{record(item.win_rate, item.wins, item.losses)}</div>
              </div>
            ))}
          </CardContent>
        </Card>
        <ActivityMap activity={home.activity} />
      </div>
      <div className="grid gap-3 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>{t("streak")}</CardTitle>
          </CardHeader>
          <CardContent>
            {home.streak.result == null
              ? t("streakNone")
              : t(home.streak.result === "win" ? "streakWin" : "streakLoss", { count: home.streak.count })}
          </CardContent>
        </Card>
        <MatchupCard title={t("best")} matchup={home.best_matchup} label={label} empty={t("matchupEmpty")} />
        <MatchupCard title={t("worst")} matchup={home.worst_matchup} label={label} empty={t("matchupEmpty")} />
      </div>
      <Card>
        <CardHeader>
          <CardTitle>{t("decks")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-3">
          {home.top_decks.map((deck) => (
            <div key={deck.deck} className="relative overflow-hidden rounded-lg bg-muted/40 px-3 py-3">
              <ArtWash artKey={deck.deck} />
              <div className="relative">
                <div className="truncate font-medium">{label(deck.deck)}</div>
                <div className="text-sm text-muted-foreground tabular-nums">
                  {record(deck.win_rate, deck.wins, deck.losses)}
                </div>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </section>
  );
}

function MatchupCard({
  title,
  matchup,
  label,
  empty,
}: {
  title: string;
  matchup: Matchup | null;
  label: (slug: string | null) => string;
  empty: string;
}) {
  return (
    <Card className="relative overflow-hidden">
      {matchup ? <ArtWash artKey={matchup.player_deck} /> : null}
      <CardHeader className="relative">
        <CardTitle>{title}</CardTitle>
        {matchup ? (
          <p>
            {label(matchup.player_deck)} · {label(matchup.opponent_deck)}
            <span className="mt-1 block text-sm text-muted-foreground tabular-nums">
              {record(matchup.win_rate, matchup.wins, matchup.losses)}
            </span>
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">{empty}</p>
        )}
      </CardHeader>
    </Card>
  );
}
