"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ActivityMap } from "@/components/home/activity-map";
import { DeckHighlightCard, StreakHighlightCard } from "@/components/shared/highlight-cards";
import { RankCard } from "@/components/shared/rank-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type HomeMode } from "@/lib/api";
import { GAME_MODES, deckLabel, record } from "@/lib/format";
import { useArchetypeNames } from "@/lib/names";

const EMPTY_MODE: Omit<HomeMode, "mode"> = {
  games: 0,
  wins: 0,
  losses: 0,
  win_rate: null,
  streak: { result: null, count: 0 },
  most_played: null,
  best_deck: null,
  worst_deck: null,
};

export function HomePage() {
  const t = useTranslations("home");
  const history = useTranslations("history");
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
  const byMode = new Map(home.modes.map((item) => [item.mode, item]));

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
      <div className="grid gap-4 lg:grid-cols-3">
        {GAME_MODES.map((mode) => {
          const item = byMode.get(mode) ?? { mode, ...EMPTY_MODE };
          return (
            <section key={mode} className="flex min-w-0 flex-col gap-3">
              <h2 className="font-heading text-base font-medium">{common(`modes.${mode}`)}</h2>
              <StreakHighlightCard
                title={t("streak")}
                streak={item.streak}
                winLabel={(count) => t("streakWin", { count })}
                lossLabel={(count) => t("streakLoss", { count })}
                empty={t("streakNone")}
              />
              <DeckHighlightCard
                title={history("mostPlayed")}
                deck={item.most_played}
                label={label}
                empty={t("deckEmpty")}
              />
              <DeckHighlightCard
                title={history("bestWinRate")}
                deck={item.best_deck}
                label={label}
                empty={t("rateEmpty")}
              />
              <DeckHighlightCard
                title={history("worstWinRate")}
                deck={item.worst_deck}
                label={label}
                empty={t("rateEmpty")}
              />
            </section>
          );
        })}
      </div>
    </section>
  );
}
