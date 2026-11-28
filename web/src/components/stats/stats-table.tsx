"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Bar, BarChart, XAxis, YAxis } from "recharts";
import { Badge } from "@/components/ui/badge";
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type DeckStat } from "@/lib/api";
import { deckLabel, record } from "@/lib/format";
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

  return (
    <section className="flex flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("decksTitle")}</h1>
        <p className="text-sm text-muted-foreground">{t("decksHint")}</p>
      </header>
      {rows.length > 0 ? (
        <ChartContainer
          config={{ rate: { label: t("winRate"), color: "var(--chart-1)" } }}
          className="aspect-auto h-56 w-full"
        >
          <BarChart
            data={rows.map((row) => ({
              name: label(row.deck),
              rate: row.win_rate == null ? 0 : Math.round(row.win_rate * 100),
            }))}
          >
            <XAxis dataKey="name" tickLine={false} axisLine={false} />
            <YAxis domain={[0, 100]} tickLine={false} axisLine={false} width={32} />
            <ChartTooltip content={<ChartTooltipContent />} />
            <Bar dataKey="rate" fill="var(--chart-1)" radius={4} />
          </BarChart>
        </ChartContainer>
      ) : null}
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
                <TableCell>{label(row.player_deck)}</TableCell>
                <TableCell>{label(row.opponent_deck)}</TableCell>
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
            <TableCell>{name(row)}</TableCell>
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

function FewGames({ games }: { games: number }) {
  const t = useTranslations("common");
  if (games >= 5) return null;
  return <Badge variant="outline">{t("few")}</Badge>;
}
