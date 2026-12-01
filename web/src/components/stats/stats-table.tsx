"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { ArtImage, ArtPicker, ArtThumb } from "@/components/art/deck-art";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type DeckStat } from "@/lib/api";
import { deckLabel, percent, record } from "@/lib/format";
import { useFilters } from "@/lib/filters";
import { useArchetypeNames } from "@/lib/names";

export function DecksPage() {
  const t = useTranslations("stats");
  const { setCode, mode, ready } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const query = useQuery({
    queryKey: ["decks", setCode, mode],
    queryFn: () => api.decks(setCode, mode),
    enabled: ready,
  });
  const rows = query.data ?? [];
  const label = (slug: string) => deckLabel(slug, names, t("unknown"));
  const [picked, setPicked] = useState<string | null>(null);

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("decksTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("decksHint")}</p>
      </header>
      {rows.length > 0 ? <DeckBars rows={rows} label={label} onPick={setPicked} /> : null}
      <ArtPicker artKey={picked} open={picked != null} onOpenChange={(open) => { if (!open) setPicked(null); }} />
      <RateTable
        rows={rows}
        empty={t("empty")}
        loading={!ready || query.isLoading}
        nameHead={t("deck")}
        name={(row) => label(row.deck)}
      />
    </section>
  );
}

export function OpponentsPage() {
  const t = useTranslations("stats");
  const { setCode, mode, ready } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const query = useQuery({
    queryKey: ["opponents", setCode, mode],
    queryFn: () => api.opponents(setCode, mode),
    enabled: ready,
  });

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("opponentsTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("opponentsHint")}</p>
      </header>
      <RateTable
        rows={query.data ?? []}
        empty={t("empty")}
        loading={!ready || query.isLoading}
        nameHead={t("deck")}
        name={(row) => deckLabel(row.deck, names, t("unknown"))}
        extraHead={t("meta")}
        extra={(row) => (row.meta_share == null ? "—" : `${row.meta_share}%`)}
      />
    </section>
  );
}

export function MatchupsPage() {
  const t = useTranslations("stats");
  const { setCode, mode, ready } = useFilters();
  const names = useArchetypeNames(setCode, ready);
  const query = useQuery({
    queryKey: ["matchups", setCode, mode],
    queryFn: () => api.matchups(setCode, mode),
    enabled: ready,
  });
  const common = useTranslations("common");
  const rows = query.data ?? [];
  const label = (slug: string) => deckLabel(slug, names, t("unknown"));

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("matchupsTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("matchupsHint")}</p>
      </header>
      {!ready || query.isLoading ? (
        <p className="text-sm text-muted-foreground">{common("loading")}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("yourDeck")}</TableHead>
              <TableHead>{t("opponentDeck")}</TableHead>
              <TableHead>{t("winRate")}</TableHead>
              <TableHead>{t("sample")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={`${row.player_deck}-${row.opponent_deck}`}>
                <TableCell><DeckName artKey={row.player_deck} name={label(row.player_deck)} /></TableCell>
                <TableCell><DeckName artKey={row.opponent_deck} name={label(row.opponent_deck)} /></TableCell>
                <TableCell className="tabular-nums">
                  {record(row.win_rate, row.wins, row.losses)}
                </TableCell>
                <TableCell>
                  <FewGames games={row.games} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </section>
  );
}

function RateTable({
  rows,
  empty,
  loading,
  nameHead,
  name,
  extraHead,
  extra,
}: {
  rows: DeckStat[];
  empty: string;
  loading: boolean;
  nameHead: string;
  name: (row: DeckStat) => string;
  extraHead?: string;
  extra?: (row: DeckStat) => string;
}) {
  const t = useTranslations("stats");
  const common = useTranslations("common");
  if (loading) return <p className="text-sm text-muted-foreground">{common("loading")}</p>;
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">{empty}</p>;
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>{nameHead}</TableHead>
          <TableHead>{t("games")}</TableHead>
          <TableHead>{t("winRate")}</TableHead>
          <TableHead>{t("sample")}</TableHead>
          {extraHead ? <TableHead>{extraHead}</TableHead> : null}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.deck}>
            <TableCell><DeckName artKey={row.deck} name={name(row)} /></TableCell>
            <TableCell className="tabular-nums">{row.games}</TableCell>
            <TableCell className="tabular-nums">{record(row.win_rate, row.wins, row.losses)}</TableCell>
            <TableCell>
              <FewGames games={row.games} />
            </TableCell>
            {extra ? <TableCell>{extra(row)}</TableCell> : null}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function DeckName({ artKey, name }: { artKey: string; name: string }) {
  return (
    <span className="flex items-center gap-2">
      <ArtThumb artKey={artKey} />
      <span>{name}</span>
    </span>
  );
}

function DeckBars({
  rows,
  label,
  onPick,
}: {
  rows: DeckStat[];
  label: (slug: string) => string;
  onPick: (deck: string) => void;
}) {
  return (
    <div className="flex h-64 items-end gap-3">
      {rows.map((row) => {
        const rate = percent(row.win_rate) ?? 0;
        return (
          <button
            key={row.deck}
            type="button"
            className="flex h-full min-w-0 flex-1 flex-col justify-end gap-1"
            onClick={() => onPick(row.deck)}
          >
            <span className="text-center text-[11px] tabular-nums text-muted-foreground">
              {record(row.win_rate, row.wins, row.losses)}
            </span>
            <span
              className={row.games < 5 ? "relative block w-full overflow-hidden rounded-md bg-muted opacity-45 ring-1 ring-foreground/15" : "relative block w-full overflow-hidden rounded-md bg-muted ring-1 ring-foreground/15 hover:ring-foreground/40"}
              style={{ height: `${Math.max(rate, 8)}%` }}
            >
              <ArtImage artKey={row.deck} className="absolute inset-0 h-full w-full" />
              <span className="absolute inset-0 bg-gradient-to-b from-transparent via-card/20 to-card" />
            </span>
            <span className="truncate text-center text-xs">{label(row.deck)}</span>
          </button>
        );
      })}
    </div>
  );
}

function FewGames({ games }: { games: number }) {
  const t = useTranslations("common");
  if (games >= 5) return null;
  return <Badge variant="outline">{t("few")}</Badge>;
}
