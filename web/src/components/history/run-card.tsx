"use client";

import { ChevronDownIcon, ChevronUpIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { ArtWash } from "@/components/art/deck-art";
import { MatchRow } from "@/components/history/match-row";
import { RunDeckButton } from "@/components/history/run-deck-button";
import { ResultDot, ResultStripe } from "@/components/shared/result-elements";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { Run } from "@/lib/api";
import { hrefWithQuery } from "@/lib/filters";

/** Collapsible Build & Battle run card showing progress dots and nested matches. */
export function RunCard({
  run,
  label,
  setName,
  query,
  locale,
}: {
  run: Run;
  label: (slug: string | null) => string;
  setName: string | null;
  query: string;
  locale: string;
}) {
  const t = useTranslations("history");
  const common = useTranslations("common");
  const [open, setOpen] = useState(false);
  const markers = Array.from({ length: 5 }, (_, index) => run.matches[index]?.result ?? "empty");
  const listed = [...run.matches].reverse();
  const Icon = open ? ChevronUpIcon : ChevronDownIcon;
  const finished = run.games >= 5;
  const stripeTone = !finished ? "neutral" : run.wins > run.losses ? "win" : "loss";

  return (
    <Card className="relative flex-row gap-0 overflow-hidden py-0">
      <ArtWash artKey={run.deck_name} />
      <ResultStripe tone={stripeTone} />
      <div className="relative flex min-w-0 flex-1 flex-col gap-4 py-4">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 py-0">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>
              {run.deck_name || t("emptyRun")}
              <span className="ml-2 tabular-nums">{run.wins}-{run.losses}</span>
            </CardTitle>
            <Badge variant="secondary">{common("modes.prerelease")}</Badge>
            {setName ? <Badge variant="outline">{setName}</Badge> : null}
          </div>
          <div className="flex items-center gap-2">
            {markers.map((marker, index) => (
              <ResultDot key={index} result={marker} />
            ))}
            {open ? <RunDeckButton run={run} /> : null}
            <Button
              variant="ghost"
              size="icon-sm"
              aria-expanded={open}
              aria-label={open ? t("collapse") : t("expand")}
              onClick={() => setOpen((current) => !current)}
            >
              <Icon />
            </Button>
          </div>
        </CardHeader>
        {open ? (
          <CardContent className="flex flex-col gap-2">
            {listed.map((match) => (
              <MatchRow
                key={match.id}
                match={match}
                href={hrefWithQuery(`/matches/${match.id}`, query)}
                yourDeck={label(match.player_deck)}
                oppDeck={label(match.opponent_deck)}
                setLabel={setName}
                locale={locale}
                inRun
              />
            ))}
          </CardContent>
        ) : null}
      </div>
    </Card>
  );
}
