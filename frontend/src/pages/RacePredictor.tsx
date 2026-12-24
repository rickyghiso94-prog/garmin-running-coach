import { useEffect, useMemo, useState } from "react";
import { api, type RacePrediction } from "../api";
import { Chart, type ChartOption } from "../components/Chart";
import { AXIS, COLORS, LEGEND, dayLabel } from "../components/chartStyle";
import { IconAlert, IconInfo } from "../components/Icons";
import { duration } from "../format";

const METHOD_COLORS: Record<string, string> = { efforts: COLORS.accent, vo2max: COLORS.violet, tanda: COLORS.blue };
const VERDICT = {
  sotto: { cls: "ok", text: "Tutti i metodi stimano un tempo sotto l'obiettivo" },
  in_range: { cls: "watch", text: "L'obiettivo è dentro l'intervallo stimato" },
  sopra: { cls: "attention", text: "Tutti i metodi stimano un tempo sopra l'obiettivo" },
};

const hms = (s: number | null | undefined) => (s == null ? "—" : duration(s));
const pace = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}/km`;

function trendOption(p: RacePrediction): ChartOption {
  const target = p.goal?.target_time_s ?? null;
  const toH = (v: unknown) => (typeof v === "number" ? +(v / 3600).toFixed(3) : null);
  const ids = p.methods.map((m) => m.id);
  const names: Record<string, string> = Object.fromEntries(p.methods.map((m) => [m.id, m.name]));
  return {
    tooltip: {
      trigger: "axis",
      valueFormatter: (v: unknown) => (typeof v === "number" ? duration(Math.round(v * 3600)) : "—"),
    },
    legend: { ...LEGEND, data: ["Stima centrale", ...ids.map((i) => names[i]), ...(target ? ["Obiettivo"] : [])] },
    grid: { left: 54, right: 16, top: 40, bottom: 28 },
    xAxis: { type: "category", data: p.trend.map((t) => dayLabel(t.day)), ...AXIS },
    yAxis: {
      type: "value", scale: true, inverse: true, ...AXIS,
      axisLabel: { ...AXIS.axisLabel, formatter: (v: number) => duration(Math.round(v * 3600)) },
    },
    series: [
      { name: "Stima centrale", type: "line", data: p.trend.map((t) => toH(t.central_s)), color: "#fff",
        lineStyle: { width: 3 }, symbolSize: 6, connectNulls: true },
      ...ids.map((id) => ({ name: names[id], type: "line", data: p.trend.map((t) => toH(t[id])), color: METHOD_COLORS[id],
        lineStyle: { width: 1.5, type: "dashed" }, showSymbol: false, connectNulls: true })),
      ...(target ? [{ name: "Obiettivo", type: "line", data: p.trend.map(() => target / 3600), color: COLORS.green,
        lineStyle: { width: 1.5, type: "dotted" }, showSymbol: false }] : []),
    ],
  };
}

function RangeBar({ p }: { p: RacePrediction }) {
  if (!p.range_s || p.central_s == null) return null;
  const target = p.goal?.target_time_s;
  const pts = [p.range_s[0], p.range_s[1], ...(target ? [target] : [])];
  const lo = Math.min(...pts) - 300;
  const hi = Math.max(...pts) + 300;
  const pos = (s: number) => `${((s - lo) / (hi - lo)) * 100}%`;
  return (
    <div className="rangebar">
      <div className="rangebar-track">
        <div className="rangebar-band" style={{ left: pos(p.range_s[0]), width: `calc(${pos(p.range_s[1])} - ${pos(p.range_s[0])})` }} />
        <div className="rangebar-mark central" style={{ left: pos(p.central_s) }}><span>{hms(p.central_s)}</span></div>
        {target && <div className="rangebar-mark target" style={{ left: pos(target) }}><span>obiettivo {hms(target)}</span></div>}
      </div>
      <div className="rangebar-scale muted small"><span>più veloce</span><span>più lento</span></div>
    </div>
  );
}

export function RacePredictor() {
  const [p, setP] = useState<RacePrediction | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.racePredictor().then(setP).catch((e) => setError(String(e))); }, []);
  const chart = useMemo(() => (p?.methods.length ? trendOption(p) : null), [p]);
  const verdict = p?.vs_target ? VERDICT[p.vs_target.verdict] : null;

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Race Predictor</h1>
          <p className="muted">Tre stime indipendenti del tempo in maratona, confrontate con il tuo obiettivo.</p>
        </div>
      </header>
      {error && <p className="error">Errore: {error}</p>}
      {!p && !error && <div className="skeleton" />}
      {p && !p.methods.length && <p className="muted">Dati insufficienti per una stima: servono corse recenti o il VO2 max.</p>}
      {p && p.central_s != null && (
        <div className="panel pred-hero">
          <div>
            <span className="kpi-label">Stima centrale (mediana dei metodi)</span>
            <div className="pred-time">{hms(p.central_s)}</div>
            <div className="muted">
              passo {pace(p.central_s / 42.195)} · intervallo {hms(p.range_s?.[0])} – {hms(p.range_s?.[1])} ·
              accordo tra i metodi <strong>{p.agreement}</strong>
            </div>
            {verdict && p.vs_target && (
              <div className={`signal ${verdict.cls} pred-verdict`}>
                <span className="signal-icon">{verdict.cls === "ok" ? <IconInfo /> : <IconAlert />}</span>
                <div>
                  <strong>{verdict.text}</strong>
                  <p>Stima centrale {p.vs_target.delta_s > 0 ? "più lenta" : "più veloce"} di {duration(Math.abs(p.vs_target.delta_s))} rispetto a {hms(p.goal?.target_time_s)}.</p>
                </div>
              </div>
            )}
          </div>
          <RangeBar p={p} />
        </div>
      )}
      {p && p.methods.length > 0 && (
        <div className="kpis methods">
          {p.methods.map((m) => (
            <div key={m.id} className="kpi" style={{ borderTop: `3px solid ${METHOD_COLORS[m.id]}` }}>
              <span className="kpi-label">{m.name}</span>
              <span className="kpi-value">{hms(m.time_s)}</span>
              <span className="kpi-hint">{m.note}</span>
            </div>
          ))}
        </div>
      )}
      {p && p.warnings.length > 0 && (
        <div className="note warn">
          {p.warnings.map((w) => <p key={w}>{w}</p>)}
        </div>
      )}
      {chart && (
        <div className="panel">
          <h2>Andamento nelle ultime 12 settimane</h2>
          <p className="muted small">Ogni punto usa le 8 settimane precedenti. Asse invertito: più in alto = più veloce.</p>
          <Chart option={chart} height={280} />
        </div>
      )}
      {p && (
        <div className="panel">
          <h2>Da cosa nasce la stima</h2>
          <ul className="plain muted small">
            <li>Km medi a settimana (8 settimane): <strong>{p.inputs.weekly_km?.toLocaleString("it-IT") ?? "—"}</strong></li>
            <li>Passo medio di tutte le corse: <strong>{p.inputs.mean_pace_s_km ? pace(p.inputs.mean_pace_s_km) : "—"}</strong></li>
            <li>Lungo più lungo (6 settimane): <strong>{p.inputs.longest_6w_km.toLocaleString("it-IT")} km</strong></li>
            <li>Migliori prestazioni dentro le corse: {p.inputs.efforts.length
              ? p.inputs.efforts.map((e) => `${(e.distance_m / 1000).toLocaleString("it-IT", { maximumFractionDigits: 1 })} km in ${hms(e.time_s)}`).join(" · ")
              : "nessuna"}</li>
          </ul>
          <p className="muted small">{p.disclaimer}</p>
        </div>
      )}
    </section>
  );
}
