import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  type Archetype,
  type CardSet,
  type DeckStat,
  type Match,
  type Matchup,
  type Summary,
  api,
} from "./api";
import { languages, setLanguage } from "./i18n";

type ThemeChoice = "light" | "dark" | "system";

function applyTheme(choice: ThemeChoice) {
  localStorage.setItem("pokelytics-theme", choice);
  const dark =
    choice === "dark" ||
    (choice === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  document.documentElement.dataset.themeChoice = choice;
}

function useCssColor(name: string) {
  const [value, setValue] = useState("#1f7a4d");
  useEffect(() => {
    const read = () =>
      setValue(getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#1f7a4d");
    read();
    const observer = new MutationObserver(read);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, [name]);
  return value;
}

export default function App() {
  const { t, i18n } = useTranslation();
  const [sets, setSets] = useState<CardSet[]>([]);
  const [setCode, setSetCode] = useState("");
  const [mode, setMode] = useState("ranked");
  const [archetypes, setArchetypes] = useState<Archetype[]>([]);
  const [theme, setTheme] = useState<ThemeChoice>(
    (localStorage.getItem("pokelytics-theme") as ThemeChoice) || "system",
  );
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    api.sets().then((rows) => {
      setSets(rows);
      setSetCode((current) => current || rows[0]?.code || "");
    }).catch(() => setSets([]));
  }, [tick]);

  useEffect(() => {
    if (!setCode) return;
    api.archetypes(setCode).then(setArchetypes).catch(() => setArchetypes([]));
  }, [setCode, tick]);

  useEffect(() => {
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyTheme("system");
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [theme]);

  const names = useMemo(() => {
    const map = new Map(archetypes.map((item) => [item.slug, item.name]));
    return (slug: string | null) => {
      if (!slug || slug === "unknown") return t("common.unknown");
      return map.get(slug) ?? slug.replaceAll("-", " ");
    };
  }, [archetypes, t]);

  async function importLogs() {
    setBusy(true);
    try {
      await api.importLogs();
      setTick((value) => value + 1);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <header className="top">
        <h1 className="brand">{t("app.name")}</h1>
        <nav className="nav">
          <NavLink to="/" end>{t("nav.summary")}</NavLink>
          <NavLink to="/decks">{t("nav.decks")}</NavLink>
          <NavLink to="/matchups">{t("nav.matchups")}</NavLink>
          <NavLink to="/opponents">{t("nav.opponents")}</NavLink>
          <NavLink to="/history">{t("nav.history")}</NavLink>
        </nav>
        <div className="controls">
          <select aria-label={t("filter.set")} value={setCode} onChange={(event) => setSetCode(event.target.value)}>
            <option value="">{t("filter.all")}</option>
            {sets.map((item) => (
              <option key={item.code} value={item.code}>{item.name}</option>
            ))}
          </select>
          <select aria-label={t("filter.mode")} value={mode} onChange={(event) => setMode(event.target.value)}>
            <option value="ranked">{t("mode.ranked")}</option>
            <option value="prerelease">{t("mode.prerelease")}</option>
            <option value="casual">{t("mode.casual")}</option>
            <option value="all">{t("filter.allModes")}</option>
          </select>
          <select aria-label={t("lang.en")} value={i18n.language} onChange={(event) => setLanguage(event.target.value)}>
            {languages.map((language) => (
              <option key={language} value={language}>{t(`lang.${language}`)}</option>
            ))}
          </select>
          <select
            aria-label={t("theme.system")}
            value={theme}
            onChange={(event) => {
              const choice = event.target.value as ThemeChoice;
              setTheme(choice);
              applyTheme(choice);
            }}
          >
            <option value="system">{t("theme.system")}</option>
            <option value="light">{t("theme.light")}</option>
            <option value="dark">{t("theme.dark")}</option>
          </select>
          <button type="button" onClick={importLogs} disabled={busy}>
            {busy ? t("common.importing") : t("common.import")}
          </button>
        </div>
      </header>
      <Routes>
        <Route path="/" element={<SummaryPage setCode={setCode} mode={mode} tick={tick} />} />
        <Route path="/decks" element={<DecksPage setCode={setCode} mode={mode} tick={tick} names={names} />} />
        <Route path="/matchups" element={<MatchupsPage setCode={setCode} mode={mode} tick={tick} names={names} />} />
        <Route path="/opponents" element={<OpponentsPage setCode={setCode} mode={mode} tick={tick} names={names} />} />
        <Route path="/history" element={<HistoryPage setCode={setCode} mode={mode} tick={tick} names={names} />} />
        <Route path="/matches/:id" element={<MatchPage archetypes={archetypes} names={names} />} />
      </Routes>
    </div>
  );
}

function rate(value: number | null, language: string) {
  if (value === null) return "—";
  return new Intl.NumberFormat(language, { style: "percent", maximumFractionDigits: 1 }).format(value);
}

function when(value: string, language: string) {
  return new Intl.DateTimeFormat(language, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function SummaryPage({ setCode, mode, tick }: { setCode: string; mode: string; tick: number }) {
  const { t, i18n } = useTranslation();
  const [data, setData] = useState<Summary | null>(null);
  const win = useCssColor("--win");
  useEffect(() => {
    api.summary(setCode, mode).then(setData).catch(() => setData(null));
  }, [setCode, mode, tick]);
  if (!data || data.games === 0) return <p className="empty">{t("summary.empty")}</p>;
  return (
    <section>
      <h1>{t("summary.title")}</h1>
      <div className="cards">
        <article className="card"><span>{t("summary.games")}</span><strong>{data.games}</strong></article>
        <article className="card"><span>{t("summary.wins")}</span><strong className="win">{data.wins}</strong></article>
        <article className="card"><span>{t("summary.losses")}</span><strong className="loss">{data.losses}</strong></article>
        <article className="card"><span>{t("summary.winRate")}</span><strong>{rate(data.win_rate, i18n.language)}</strong></article>
        <article className="card"><span>{t("summary.wentFirst")}</span><strong>{rate(data.went_first_win_rate, i18n.language)}</strong></article>
        <article className="card"><span>{t("summary.wentSecond")}</span><strong>{rate(data.went_second_win_rate, i18n.language)}</strong></article>
        <article className="card">
          <span>{t("summary.streak")}</span>
          <strong>
            {data.streak.result
              ? t("summary.streakValue", { count: data.streak.count, result: t(`result.${data.streak.result}`) })
              : "—"}
          </strong>
        </article>
      </div>
      <div className="panel" style={{ height: 220, marginTop: "1rem" }}>
        <ResponsiveContainer>
          <BarChart data={[{ name: t("summary.wins"), value: data.wins }, { name: t("summary.losses"), value: data.losses }]}>
            <XAxis dataKey="name" stroke={win} />
            <YAxis allowDecimals={false} stroke={win} />
            <Tooltip />
            <Bar dataKey="value" fill={win} radius={6} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

function DecksPage({
  setCode, mode, tick, names,
}: { setCode: string; mode: string; tick: number; names: (slug: string | null) => string }) {
  const { t, i18n } = useTranslation();
  const [rows, setRows] = useState<DeckStat[]>([]);
  const win = useCssColor("--win");
  useEffect(() => {
    api.decks(setCode, mode).then(setRows).catch(() => setRows([]));
  }, [setCode, mode, tick]);
  if (rows.length === 0) return <p className="empty">{t("decks.empty")}</p>;
  return (
    <section>
      <h1>{t("decks.title")}</h1>
      <p className="hint">{t("decks.hint")}</p>
      <div className="panel" style={{ height: 240 }}>
        <ResponsiveContainer>
          <BarChart data={rows.map((row) => ({ name: names(row.deck), games: row.games }))}>
            <XAxis dataKey="name" stroke={win} interval={0} />
            <YAxis allowDecimals={false} stroke={win} />
            <Tooltip />
            <Bar dataKey="games" fill={win} radius={6} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="panel">
        <table>
          <thead>
            <tr>
              <th>{t("decks.deck")}</th>
              <th>{t("decks.games")}</th>
              <th>{t("decks.wins")}</th>
              <th>{t("decks.losses")}</th>
              <th>{t("decks.winRate")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.deck}>
                <td>{names(row.deck)}</td>
                <td>{row.games}</td>
                <td className="win">{row.wins}</td>
                <td className="loss">{row.losses}</td>
                <td>{rate(row.win_rate, i18n.language)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function MatchupsPage({
  setCode, mode, tick, names,
}: { setCode: string; mode: string; tick: number; names: (slug: string | null) => string }) {
  const { t, i18n } = useTranslation();
  const [rows, setRows] = useState<Matchup[]>([]);
  useEffect(() => {
    api.matchups(setCode, mode).then(setRows).catch(() => setRows([]));
  }, [setCode, mode, tick]);
  if (rows.length === 0) return <p className="empty">{t("matchups.empty")}</p>;
  return (
    <section>
      <h1>{t("matchups.title")}</h1>
      <p className="hint">{t("matchups.hint")}</p>
      <div className="panel">
        <table>
          <thead>
            <tr>
              <th>{t("matchups.you")}</th>
              <th>{t("matchups.opponent")}</th>
              <th>{t("matchups.record")}</th>
              <th>{t("matchups.winRate")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={`${row.player_deck}-${row.opponent_deck}`}>
                <td>{names(row.player_deck)}</td>
                <td>{names(row.opponent_deck)}</td>
                <td>{row.wins}/{row.games}</td>
                <td className={row.games < 5 ? "few" : undefined}>
                  {rate(row.win_rate, i18n.language)}
                  {row.games < 5 ? ` · ${t("matchups.few")}` : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function OpponentsPage({
  setCode, mode, tick, names,
}: { setCode: string; mode: string; tick: number; names: (slug: string | null) => string }) {
  const { t, i18n } = useTranslation();
  const [rows, setRows] = useState<DeckStat[]>([]);
  useEffect(() => {
    api.opponents(setCode, mode).then(setRows).catch(() => setRows([]));
  }, [setCode, mode, tick]);
  if (rows.length === 0) return <p className="empty">{t("opponents.empty")}</p>;
  return (
    <section>
      <h1>{t("opponents.title")}</h1>
      <p className="hint">{t("opponents.hint")}</p>
      <div className="panel">
        <table>
          <thead>
            <tr>
              <th>{t("opponents.deck")}</th>
              <th>{t("opponents.games")}</th>
              <th>{t("opponents.winRate")}</th>
              <th>{t("opponents.meta")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.deck}>
                <td>{names(row.deck)}</td>
                <td>{row.games}</td>
                <td>{rate(row.win_rate, i18n.language)}</td>
                <td>{row.meta_share === null || row.meta_share === undefined ? "—" : `${row.meta_share}%`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function HistoryPage({
  setCode, mode, tick, names,
}: { setCode: string; mode: string; tick: number; names: (slug: string | null) => string }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [rows, setRows] = useState<Match[]>([]);
  useEffect(() => {
    api.matches(setCode, mode).then(setRows).catch(() => setRows([]));
  }, [setCode, mode, tick]);
  if (rows.length === 0) return <p className="empty">{t("history.empty")}</p>;
  return (
    <section>
      <h1>{t("history.title")}</h1>
      <div className="panel">
        <table>
          <thead>
            <tr>
              <th>{t("history.when")}</th>
              <th>{t("history.opponent")}</th>
              <th>{t("history.result")}</th>
              <th>{t("history.yourDeck")}</th>
              <th>{t("history.oppDeck")}</th>
              <th>{t("history.mode")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} onClick={() => navigate(`/matches/${row.id}`)} style={{ cursor: "pointer" }}>
                <td>{when(row.played_at, i18n.language)}</td>
                <td>{row.opponent}</td>
                <td className={row.result}>{t(`result.${row.result}`)}</td>
                <td>{names(row.player_deck)}</td>
                <td>{names(row.opponent_deck)}</td>
                <td>{t(`mode.${row.mode}`, { defaultValue: row.mode })}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function MatchPage({ archetypes, names }: { archetypes: Archetype[]; names: (slug: string | null) => string }) {
  const { t, i18n } = useTranslation();
  const { id } = useParams();
  const [match, setMatch] = useState<Match | null>(null);
  const [missing, setMissing] = useState(false);
  const [playerDeck, setPlayerDeck] = useState("");
  const [opponentDeck, setOpponentDeck] = useState("");
  const [mode, setMode] = useState("ranked");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!id) return;
    api.match(Number(id)).then((row) => {
      setMatch(row);
      setPlayerDeck(row.player_deck ?? "");
      setOpponentDeck(row.opponent_deck ?? "");
      setMode(row.mode);
    }).catch(() => setMissing(true));
  }, [id]);

  if (missing) return <p className="empty">{t("match.missing")}</p>;
  if (!match) return null;

  async function save() {
    if (!match) return;
    const updated = await api.updateMatch(match.id, {
      player_deck: playerDeck,
      opponent_deck: opponentDeck,
      mode,
    });
    setMatch({ ...match, ...updated });
    setSaved(true);
  }

  return (
    <section>
      <p><NavLink to="/history">{t("match.back")}</NavLink></p>
      <h1>{match.opponent}</h1>
      <p className={match.result}>{t(`result.${match.result}`)} · {when(match.played_at, i18n.language)}</p>
      <div className="detail-grid">
        <article className="card"><span>{t("match.coin")}</span><strong>{match.won_coin ? t("coin.won") : t("coin.lost")}</strong></article>
        <article className="card"><span>{t("match.turn")}</span><strong>{match.went_first ? t("turnOrder.first") : t("turnOrder.second")}</strong></article>
        <article className="card"><span>{t("match.mulligans")}</span><strong>{match.player_mulligans} / {match.opponent_mulligans}</strong></article>
        <article className="card"><span>{t("match.prizes")}</span><strong>{match.player_prizes} / {match.opponent_prizes}</strong></article>
        <article className="card"><span>{t("match.turns")}</span><strong>{match.turns}</strong></article>
        <article className="card"><span>{t("match.errors")}</span><strong>{match.client_errors}</strong></article>
        <article className="card"><span>{t("match.reason")}</span><strong>{t(`reason.${match.reason}`, { defaultValue: match.reason })}</strong></article>
      </div>
      <div className="edit">
        <label>
          {t("match.yourDeck")}
          <DeckSelect value={playerDeck} archetypes={archetypes} onChange={setPlayerDeck} />
        </label>
        <label>
          {t("match.oppDeck")}
          <DeckSelect value={opponentDeck} archetypes={archetypes} onChange={setOpponentDeck} />
        </label>
        <label>
          {t("match.mode")}
          <select value={mode} onChange={(event) => setMode(event.target.value)}>
            <option value="ranked">{t("mode.ranked")}</option>
            <option value="prerelease">{t("mode.prerelease")}</option>
            <option value="casual">{t("mode.casual")}</option>
          </select>
        </label>
        <button type="button" onClick={save}>{saved ? t("match.saved") : t("match.save")}</button>
      </div>
      <h2>{t("match.log")}</h2>
      <pre className="log">{highlightLog(match.battle_log ?? "", false)}</pre>
      <h2>{t("match.client")}</h2>
      <p className="hint">{names(match.player_deck)} · {names(match.opponent_deck)}</p>
      <pre className="log">{highlightLog(match.client_log ?? "", true)}</pre>
    </section>
  );
}

function DeckSelect({
  value, archetypes, onChange,
}: { value: string; archetypes: Archetype[]; onChange: (value: string) => void }) {
  const { t } = useTranslation();
  return (
    <select value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{t("common.unknown")}</option>
      {archetypes.map((item) => (
        <option key={item.slug} value={item.slug}>{item.name}</option>
      ))}
    </select>
  );
}

function highlightLog(text: string, errors: boolean) {
  return text.split("\n").map((line, index) => {
    const marked = line.endsWith("'s Turn") || line === "Setup" || (errors && line.includes("NullReferenceException"));
    const className = errors && line.includes("NullReferenceException") ? "error" : marked ? "turn" : undefined;
    return (
      <span key={`${index}-${line.slice(0, 12)}`} className={className}>
        {line}
        {"\n"}
      </span>
    );
  });
}
