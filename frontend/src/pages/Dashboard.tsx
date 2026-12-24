import { useEffect, useMemo, useState } from "react";
import { api, type ActivityItem, type Performance, type Readiness, type Status, type WeekStats } from "../api";
import { Chart, type ChartOption } from "../components/Chart";
import { AXIS, COLORS, dayLabel } from "../components/chartStyle";
import { ReadinessCard } from "../components/ReadinessCard";
import { WeeklyBriefingPanel } from "../components/BriefingPanel";
import { ZoneBar } from "../components/ZoneBar";
import { duration } from "../format";

function delta(now: number, before: number, unit = "") {
  if (!before) return "";
  const d = now - before;
  return `${d >= 0 ? "+" : ""}${Math.round(d)}${unit} vs 7 giorni prima`;
}

function WeekKpis({ cur, prev }: { cur: WeekStats; prev?: WeekStats }) {
  return (
    <>
      <div className="kpi"><span className="kpi-label">Km ultimi 7 giorni</span><span className="kpi-value">{cur.km.toFixed(1).replace(".", ",")}</span><span className="kpi-hint">{prev ? delta(cur.km, prev.km, " km") : ""}</span></div>
      <div className="kpi"><span className="kpi-label">Corse</span><span className="kpi-value">{cur.runs}</span><span className="kpi-hint">lungo {cur.longest_km ? `${cur.longest_km.toFixed(1).replace(".", ",")} km` : "—"}</span></div>
      <div className="kpi"><span className="kpi-label">Carico 7 giorni</span><span className="kpi-value">{Math.round(cur.load)}</span><span className="kpi-hint">{prev ? delta(cur.load, prev.load) : ""}</span></div>
    </>
  );
}

function kmOption(weeks: WeekStats[]): ChartOption {
  return {
    tooltip: { trigger: "axis", valueFormatter: (v: unknown) => `${v} km` },
    grid: { left: 36, right: 8, top: 12, bottom: 24 },
    xAxis: { type: "category", data: weeks.map((w) => dayLabel(w.week)), ...AXIS },
    yAxis: { type: "value", ...AXIS },
    series: [{
      type: "bar", name: "Km", barMaxWidth: 22, itemStyle: { borderRadius: [4, 4, 0, 0] },
      data: weeks.map((w, i) => ({ value: w.km, itemStyle: { color: i === weeks.length - 1 ? COLORS.accent : "#3a4356" } })),
    }],
  };
}

export function Dashboard({ onOpen }: { onOpen: (id: number) => void }) {
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [perf, setPerf] = useState<Performance | null>(null);
  const [last, setLast] = useState<ActivityItem | null | undefined>(undefined);
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fail = (e: unknown) => setError(String(e));
    api.recovery(14).then((r) => setReadiness(r.readiness)).catch(fail);
    api.performance(84).then(setPerf).catch(fail);
    api.activities("running", 1).then((r) => setLast(r.items[0] ?? null)).catch(fail);
    api.status().then(setStatus).catch(() => undefined);
  }, []);

  const weeks = perf?.weeks ?? [];
  const cur = perf?.last7;
  const prev = perf?.prev7;
  const load = perf?.load[perf.load.length - 1];
  const chart = useMemo(() => (weeks.length ? kmOption(weeks) : null), [weeks]);
  const g = status?.goal_race;
  const daysToRace = g ? Math.ceil((new Date(g.date).getTime() - Date.now()) / 86_400_000) : null;

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Dashboard</h1>
          <p className="muted">
            {new Date().toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" })}
            {g && daysToRace != null && daysToRace >= 0 && <> · <strong className="accent">{daysToRace} giorni</strong> a {g.name}</>}
          </p>
        </div>
      </header>
      {error && <p className="error">Errore: {error}</p>}
      {!readiness && !error && <div className="skeleton" />}
      {readiness && <ReadinessCard r={readiness} />}

      {cur && (
        <div className="kpis">
          <WeekKpis cur={cur} prev={prev} />
          {load && (
            <div className="kpi">
              <span className="kpi-label">Forma (TSB)</span>
              <span className="kpi-value">{load.tsb > 0 ? "+" : ""}{Math.round(load.tsb)}</span>
              <span className="kpi-hint">fondo {Math.round(load.ctl)} · fatica {Math.round(load.atl)}</span>
            </div>
          )}
        </div>
      )}

      <div className="grid2">
        {last !== undefined && (
          <div className="panel">
            <h2>Ultima corsa</h2>
            {last ? (
              <button className="last-run" onClick={() => onOpen(last.id)}>
                <div className="last-run-top">
                  <strong>{last.workout ?? last.name ?? "Corsa"}</strong>
                  <span className="muted small">{new Date(last.date).toLocaleDateString("it-IT", { weekday: "short", day: "numeric", month: "short" })}</span>
                </div>
                <div className="last-run-stats">
                  <span><strong>{last.distance_km?.toFixed(2).replace(".", ",") ?? "—"}</strong> km</span>
                  <span><strong>{last.duration_s ? duration(last.duration_s) : "—"}</strong></span>
                  <span><strong>{last.pace ?? "—"}</strong></span>
                  <span><strong>{last.avg_hr ?? "—"}</strong> bpm</span>
                </div>
                {last.zone_seconds && <ZoneBar seconds={last.zone_seconds} />}
                <span className="muted small">Apri dettaglio e briefing per il coach →</span>
              </button>
            ) : <p className="muted">Nessuna corsa sincronizzata.</p>}
          </div>
        )}
        {chart && (
          <div className="panel">
            <h2>Km nelle ultime 12 settimane</h2>
            <Chart option={chart} height={200} />
          </div>
        )}
      </div>

      <WeeklyBriefingPanel />
    </section>
  );
}
