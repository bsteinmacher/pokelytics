"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { useEffect, useState, type ReactNode } from "react";
import { ArtWash } from "@/components/art/deck-art";
import { RankPoints } from "@/components/history/rank-points";
import { ResultStripe } from "@/components/shared/result-elements";
import { Badge } from "@/components/ui/badge";
import type { Match } from "@/lib/api";
import { formatEnding, named, relativeTime } from "@/lib/format";

function useCoinFacts(
  match: Match,
  opponentName: string | null | undefined,
  turnOrderLabel: string | null,
) {
  const history = useTranslations("history");
  const common = useTranslations("common");
  const choice = match.coin_choice;
  const caller = choice
    ? choice.side === "player"
      ? common("you")
      : named(opponentName, history("opponent"))
    : null;
  return [
    caller && choice ? `${caller} · ${history(choice.call)}` : null,
    match.won_coin == null ? null : history(match.won_coin ? "wonCoinBadge" : "lostCoinBadge"),
    turnOrderLabel,
  ].filter((item): item is string => Boolean(item));
}

function SideSummary({
  name,
  deck,
  artKey,
  knockouts,
  damage,
  prizes,
  muted = false,
  align = "right",
  extra = null,
}: {
  name: string;
  deck: string;
  artKey: string | null;
  knockouts: number | null | undefined;
  damage: number | null | undefined;
  prizes: number | null;
  muted?: boolean;
  align?: "left" | "right";
  extra?: ReactNode;
}) {
  const history = useTranslations("history");
  const combat =
    knockouts != null && damage != null
      ? `${history("knockouts", { count: knockouts })} · ${history("damageDealt", { count: damage })}`
      : null;
  return (
    <div className={muted ? "relative h-full min-w-0 overflow-hidden text-muted-foreground" : "relative h-full min-w-0 overflow-hidden"}>
      <ArtWash artKey={artKey} align={align} bottom />
      <div className={align === "left" ? "relative ml-[42%] text-right" : "relative"}>
        <div className={muted ? "truncate font-medium" : "truncate font-medium text-foreground"}>
          {[name, deck].filter(Boolean).join(" · ")}
        </div>
        {combat ? <div className="text-sm text-muted-foreground">{combat}</div> : extra}
        {prizes != null ? (
          <div className="text-sm text-muted-foreground">{history("prizeCount", { count: prizes })}</div>
        ) : null}
      </div>
    </div>
  );
}

function ManualFacts({ match }: { match: Match }) {
  const common = useTranslations("common");
  const turnLabel =
    match.went_first == null ? null : common(match.went_first ? "turnOrder.first" : "turnOrder.second");
  const parts = useCoinFacts(match, match.opponent, turnLabel);
  if (parts.length === 0) return null;
  return <div className="text-sm text-muted-foreground">{parts.join(" · ")}</div>;
}

/** Single match card row in timeline or inside a Build & Battle run. */
export function MatchRow({
  match,
  href,
  yourDeck,
  oppDeck,
  setLabel,
  locale,
  inRun = false,
}: {
  match: Match;
  href: string;
  yourDeck: string;
  oppDeck: string;
  setLabel: string | null;
  locale: string;
  inRun?: boolean;
}) {
  const common = useTranslations("common");
  const history = useTranslations("history");
  const [when, setWhen] = useState(match.played_at.replace("T", " ").slice(0, 16));
  useEffect(() => {
    setWhen(relativeTime(match.played_at, locale));
  }, [match.played_at, locale]);

  const you = match.brief?.player;
  const them = match.brief?.opponent;
  const ending = formatEnding(match.reason, match.result, history, common);
  const turnLabel =
    match.went_first == null ? null : history(match.went_first ? "wentFirstBadge" : "wentSecondBadge");
  const coinParts = useCoinFacts(match, them?.name || match.opponent, turnLabel);
  const seals = [
    ...coinParts,
    match.player_mulligans > 0 ? history("mulliganCount", { count: match.player_mulligans }) : null,
    ending || null,
  ].filter((item): item is string => Boolean(item));

  return (
    <Link href={href} className="relative flex min-w-0 overflow-hidden rounded-xl bg-card ring-1 ring-foreground/10">
      <ResultStripe tone={match.result === "win" ? "win" : "loss"} />
      <div className="relative flex min-w-0 flex-1 flex-col gap-3 px-4 py-3">
        <div className="grid gap-3 sm:grid-cols-[11rem_minmax(0,1fr)_minmax(0,1fr)] sm:items-stretch">
          <div>
            <div className={match.result === "win" ? "font-medium text-win" : "font-medium text-loss"}>
              {common(`result.${match.result}`)}
            </div>
            <div className="text-xs text-muted-foreground">{when}</div>
            {match.turns ? (
              <div className="text-xs text-muted-foreground">{history("turnCount", { count: match.turns })}</div>
            ) : null}
            {!inRun || match.manual ? (
              <div className="mt-2 flex flex-wrap gap-1">
                {inRun ? null : (
                  <Badge variant="secondary">
                    {common(`modes.${match.mode as "ranked" | "prerelease" | "casual"}`)}
                  </Badge>
                )}
                <RankPoints delta={match.rank_delta} shared={match.rank_shared} />
                {!inRun && setLabel ? <Badge variant="outline">{setLabel}</Badge> : null}
                {match.manual ? <Badge variant="outline">{history("noLog")}</Badge> : null}
              </div>
            ) : null}
          </div>
          <SideSummary
            name={you?.name || common("you")}
            deck={yourDeck}
            artKey={match.player_deck}
            knockouts={you?.knockouts}
            damage={you?.damage}
            prizes={you?.prizes ?? match.player_prizes}
            extra={<ManualFacts match={match} />}
          />
          <SideSummary
            name={them?.name || match.opponent || history("opponent")}
            deck={oppDeck}
            artKey={match.opponent_deck}
            knockouts={them?.knockouts}
            damage={them?.damage}
            prizes={them?.prizes ?? match.opponent_prizes}
            muted
            align="left"
          />
        </div>
        {seals.length > 0 ? (
          <div className="flex flex-wrap gap-1">
            {seals.map((seal) => (
              <Badge key={seal} variant="secondary">
                {seal}
              </Badge>
            ))}
          </div>
        ) : null}
      </div>
    </Link>
  );
}
