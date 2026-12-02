"use client";

import { useLocale, useTranslations } from "next-intl";
import { useSyncExternalStore } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { HomeView } from "@/lib/api";

const WINDOW_DAYS = 120;

type ActivityDay = HomeView["activity"][number];

export function ActivityMap({ activity }: { activity: HomeView["activity"] }) {
  const t = useTranslations("home");
  const locale = useLocale();
  const todayKey = useTodayKey();
  const today = todayKey ? parseDay(todayKey) : null;
  const weeks = today ? buildWeeks(today) : [];
  const start = today ? windowStart(today) : null;
  const byDay = new Map(activity.map((item) => [item.day, item]));
  const shown =
    start && today
      ? activity.filter((item) => item.day >= isoDay(start) && item.day <= isoDay(today))
      : [];
  const games = shown.reduce((sum, item) => sum + item.games, 0);
  const days = shown.length;
  const weekdays = weekdayLabels(locale);
  const month = new Intl.DateTimeFormat(locale, { month: "short" });
  const dayLabel = new Intl.DateTimeFormat(locale, { day: "numeric", month: "short" });

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>{t("activity")}</CardTitle>
        {today ? (
          <p className="text-sm text-muted-foreground tabular-nums">
            {t("activityGames", { count: games })}
            <span aria-hidden="true"> · </span>
            {t("activityDays", { count: days })}
          </p>
        ) : null}
      </CardHeader>
      <CardContent>
        {today && start ? (
          <div className="overflow-x-auto">
            <div className="flex w-max gap-1">
              <div className="flex w-9 shrink-0 flex-col gap-1">
                <span className="h-4" />
                {weekdays.map((label) => (
                  <span
                    key={label}
                    className="flex h-3 items-center justify-end text-[10px] leading-none text-muted-foreground"
                  >
                    {label}
                  </span>
                ))}
              </div>
              {weeks.map((week) => {
                const visible = week.filter((day) => day >= start && day <= today);
                const marker = visible.find((day) => day.getDate() === 1) ?? (week === weeks[0] ? visible[0] : undefined);
                return (
                  <div key={isoDay(week[0])} className="flex w-3 shrink-0 flex-col gap-1">
                    <span className="h-4 text-[10px] leading-4 whitespace-nowrap text-muted-foreground">
                      {marker ? month.format(marker) : ""}
                    </span>
                    {week.map((day) => (
                      <DayCell
                        key={isoDay(day)}
                        day={day}
                        entry={byDay.get(isoDay(day))}
                        start={start}
                        today={today}
                        label={cellLabel(day, byDay.get(isoDay(day)), dayLabel, t)}
                      />
                    ))}
                  </div>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="h-28" />
        )}
        <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            {t("badDay")}
            <Swatch color={mix("var(--loss)", 100)} />
            <Swatch color={mix("var(--loss)", 55)} />
            <Swatch color={mix("var(--muted-foreground)", 45)} />
            <Swatch color={mix("var(--win)", 55)} />
            <Swatch color={mix("var(--win)", 100)} />
            {t("goodDay")}
          </span>
          <span className="inline-flex items-center gap-1">
            {[1, 3, 5, 7].map((count) => (
              <Swatch key={count} color={mix("var(--muted-foreground)", strength(count))} />
            ))}
            {t("gamesScale")}
          </span>
        </div>
      </CardContent>
    </Card>
  );
}

function DayCell({
  day,
  entry,
  start,
  today,
  label,
}: {
  day: Date;
  entry: ActivityDay | undefined;
  start: Date;
  today: Date;
  label: string;
}) {
  if (day < start || day > today) {
    return <span className="size-3" aria-hidden="true" />;
  }
  return (
    <span
      role="img"
      title={label}
      aria-label={label}
      className="size-3 rounded-sm bg-muted"
      style={entry ? { backgroundColor: dayColor(entry) } : undefined}
    />
  );
}

function Swatch({ color }: { color: string }) {
  return <span aria-hidden="true" className="size-3 rounded-sm" style={{ backgroundColor: color }} />;
}

function cellLabel(
  day: Date,
  entry: ActivityDay | undefined,
  format: Intl.DateTimeFormat,
  t: ReturnType<typeof useTranslations<"home">>,
) {
  const date = format.format(day);
  if (!entry) return date;
  return t("activityDay", { date, games: entry.games, wins: entry.wins, losses: entry.losses });
}

function dayColor(entry: ActivityDay) {
  const tone =
    entry.wins > entry.losses ? "var(--win)" : entry.losses > entry.wins ? "var(--loss)" : "var(--muted-foreground)";
  return mix(tone, strength(entry.games));
}

function strength(games: number) {
  return Math.round(22 + (Math.min(games, 7) / 7) * 78);
}

function mix(color: string, percent: number) {
  return `color-mix(in oklch, ${color} ${percent}%, var(--muted))`;
}

function windowStart(today: Date) {
  const start = new Date(today);
  start.setDate(start.getDate() - (WINDOW_DAYS - 1));
  return start;
}

function buildWeeks(today: Date) {
  const cursor = windowStart(today);
  cursor.setDate(cursor.getDate() - cursor.getDay());
  const weeks: Date[][] = [];
  while (cursor.getTime() <= today.getTime()) {
    const week: Date[] = [];
    for (let index = 0; index < 7; index += 1) {
      week.push(new Date(cursor));
      cursor.setDate(cursor.getDate() + 1);
    }
    weeks.push(week);
  }
  return weeks;
}

function weekdayLabels(locale: string) {
  const sunday = new Date(2026, 0, 4);
  const format = new Intl.DateTimeFormat(locale, { weekday: "short" });
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(sunday);
    date.setDate(sunday.getDate() + index);
    return format.format(date).replace(".", "");
  });
}

function useTodayKey() {
  return useSyncExternalStore(
    () => () => {},
    () => isoDay(new Date()),
    () => "",
  );
}

function parseDay(value: string) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function isoDay(date: Date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}
