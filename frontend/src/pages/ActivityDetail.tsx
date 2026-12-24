import { useEffect, useMemo, useState } from "react";
import { api, type ActivityDetail as Detail, type StreamData } from "../api";
import { BriefingPanel } from "../components/BriefingPanel";
import { Chart, type ChartOption } from "../components/Chart";
import { IconAlert, IconCheck, IconInfo, SportIcon } from "../components/Icons";
import { TargetBand } from "../components/TargetBand";
import { TechniquePanel } from "../components/TechniquePanel";
import { ZONE_COLORS as ZC, ZoneBar } from "../components/ZoneBar";
import { dateLong, duration, num, paceLabel, paceMinPerKm, smooth, time } from "../format";

const STATUS: Record<string, { label: string; cls: string }> = {
  in_target: { label: "in target", cls: "good" },
  faster: { label: "più veloce", cls: "warn" },
  slower: { label: "più lento", cls: "warn" },
  hr_above: { label: "FC sopra", cls: "warn" },
  hr_below: { label: "FC sotto", cls: "mid" },
  no_target: { label: "libero", cls: "neutral" },
  no_data: { label: "n/d", cls: "neutral" },
};

const ZONE_COLORS = ["Z0", "Z1", "Z2", "Z3", "Z4", "Z5"].map((z) => ZC[z]);

const axisBase = { axisLine: { lineStyle: { color: "#3a4150" } }, axisLabel: { color: "#8b93a3" }, splitLine: { lineStyle: { color: "#222834" } } };

function distanceAxis(s: StreamData) {
  return { type: "category" as const, data: s.distance_km.map((d) => (d == null ? "" : d.toFixed(2))), name: "km",
    ...axisBase, axisLabel: { color: "#8b93a3", interval: Math.ceil(s.distance_km.length / 8) } };
}

function paceHrOption(s: StreamData): ChartOption {
  const pace = smooth(s.speed_ms.map(paceMinPerKm), 7);
  const gap = smooth(s.gap_speed_ms.map(paceMinPerKm), 7);
  const values = pace.filter((v): v is number => v != null).sort((a, b) => a - b);
  const p = (q: number) => values[Math.floor(q * (values.length - 1))] ?? 5;
  return {
    tooltip: { trigger: "axis", valueFormatter: (v: unknown) => (typeof v === "number" ? v.toFixed(2) : "—") },
    legend: { data: ["Passo", "Passo corretto (GAP)", "FC"], textStyle: { color: "#aeb5c2" }, top: 0, icon: "roundRect", itemWidth: 12, itemHeight: 4 },
    grid: { left: 50, right: 50, top: 40, bottom: 50 },
    xAxis: distanceAxis(s),
    yAxis: [
      { type: "value", name: "min/km", inverse: true, min: Math.floor(p(0.02) * 2) / 2, max: Math.ceil(p(0.98) * 2) / 2,
        ...axisBase, axisLabel: { color: "#8b93a3", formatter: (v: number) => paceLabel(v) } },
      { type: "value", name: "bpm", scale: true, ...axisBase, splitLine: { show: false } },
    ],
    dataZoom: [{ type: "inside" }, { type: "slider", height: 16, bottom: 8 }],
    series: [
      { name: "Passo", type: "line", data: pace, showSymbol: false, lineStyle: { width: 1.5 }, color: "#38bdf8" },
      { name: "Passo corretto (GAP)", type: "line", data: gap, showSymbol: false, lineStyle: { width: 1, type: "dashed" }, color: "#a78bfa" },
      { name: "FC", type: "line", yAxisIndex: 1, data: s.heart_rate, showSymbol: false, lineStyle: { width: 1.5 }, color: "#f43f5e" },
    ],
  };
}

function lineOption(s: StreamData, series: { name: string; data?: (number | null)[]; color: string; unit: string }[]): ChartOption {
  const present = series.filter((x) => x.data && x.data.some((v) => v != null));
  return {
    tooltip: { trigger: "axis" },
    legend: { data: present.map((x) => x.name), textStyle: { color: "#aeb5c2" }, top: 0, icon: "roundRect", itemWidth: 12, itemHeight: 4 },
    grid: { left: 50, right: 50, top: 40, bottom: 30 },
    xAxis: distanceAxis(s),
    yAxis: present.slice(0, 2).map((x, i) => ({ type: "value", name: x.unit, scale: true, ...axisBase,
      splitLine: { show: i === 0, lineStyle: { color: "#222834" } } })),
    series: present.map((x, i) => ({ name: x.name, type: "line", yAxisIndex: Math.min(i, 1), data: smooth(x.data!, 9),
      showSymbol: false, lineStyle: { width: 1.3 }, color: x.color })),
  };
}

function zonesOption(d: Detail): ChartOption | null {
  const sec = d.zones.seconds;
  if (!sec) return null;
  const f = d.zones.floors;
  const labels = ["Z0", "Z1", "Z2", "Z3", "Z4", "Z5"].map((z, i) =>
    f ? (i === 0 ? `${z} <${f[0]}` : i < 5 ? `${z} ${f[i - 1]}-${f[i] - 1}` : `${z} ≥${f[4]}`) : z);
  return {
    tooltip: { trigger: "axis", valueFormatter: (v: unknown) => `${Number(v).toFixed(1)} min` },
    grid: { left: 90, right: 30, top: 10, bottom: 25 },
    xAxis: { type: "value", name: "min", ...axisBase },
    yAxis: { type: "category", data: labels, ...axisBase },
    series: [{ type: "bar", data: ["Z0", "Z1", "Z2", "Z3", "Z4", "Z5"].map((z, i) => ({
      value: (sec[z] ?? 0) / 60, itemStyle: { color: ZONE_COLORS[i] } })) }],
  };
}

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="kpi">
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {hint && <span className="kpi-hint">{hint}</span>}
    </div>
  );
}

export function ActivityDetail({ id, onBack }: { id: number; onBack: () => void }) {
  const [d, setD] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setD(null);
    api.activity(id).then(setD).catch((e) => setError(String(e)));
  }, [id]);

  const charts = useMemo(() => {
    if (!d?.stream) return null;
    const s = d.stream;
    return {
      paceHr: paceHrOption(s),
      altitude: s.altitude_m ? lineOption(s, [{ name: "Altitudine", data: s.altitude_m, color: "#94a3b8", unit: "m" }]) : null,
      powerCad: lineOption(s, [
        { name: "Potenza", data: s.power_w, color: "#facc15", unit: "W" },
        { name: "Cadenza", data: s.cadence_spm, color: "#34d399", unit: "passi/min" },
      ]),
      dynamics: lineOption(s, [
        { name: "Tempo di contatto", data: s.gct_ms, color: "#fb923c", unit: "ms" },
        { name: "Oscillazione verticale", data: s.vertical_oscillation_mm, color: "#60a5fa", unit: "mm" },
      ]),
      zones: zonesOption(d),
    };
  }, [d]);

  if (error) return <p className="error">Errore: {error}</p>;
  if (!d) return <p className="muted">Caricamento…</p>;
  const sm = d.summary;
  const isRun = d.sport_group === "running";

  return (
    <section>
      <button className="back" onClick={onBack}>← Attività</button>
      <header className="hero">
        <div className="hero-top">
          <span className={`act-icon big ${d.sport_group}`}><SportIcon group={d.sport_group} size={26} /></span>
          <div>
            <h1>{d.workout ?? d.name ?? d.sport}</h1>
            <p className="muted">
              {dateLong(d.date)} · {time(d.date)} · {d.sport}
              {d.te_label && <span className="tag">{d.te_label}</span>}
            </p>
          </div>
        </div>
        <div className="hero-stats">
          {d.distance_km != null && <div><strong>{num(d.distance_km, 2)}</strong><span>km</span></div>}
          <div><strong>{duration(d.duration_s)}</strong><span>tempo</span></div>
          {d.pace && <div><strong>{d.pace.replace("/km", "")}</strong><span>passo /km{sm.gap_pace ? ` · GAP ${String(sm.gap_pace).replace("/km", "")}` : ""}</span></div>}
          {d.avg_hr != null && <div><strong>{d.avg_hr}</strong><span>bpm medi{sm.max_hr ? ` · max ${Math.round(Number(sm.max_hr))}` : ""}</span></div>}
        </div>
        <ZoneBar seconds={d.zones.seconds} height={8} />
      </header>

      <div className="kpis">
        <Kpi label="Carico" value={num(d.training_load)} hint="Garmin" />
        <Kpi label="Training Effect" value={`${num(sm.aerobic_te, 1)} / ${num(sm.anaerobic_te, 1)}`} hint="aerobico / anaerobico" />
        {d.feedback.rpe != null && <Kpi label="RPE" value={d.feedback.rpe != null ? `${d.feedback.rpe}/10` : "—"} hint={d.feedback.feel ?? undefined} />}
        {isRun && <Kpi label="Decoupling" value={d.derived.decoupling_pct != null ? `${num(d.derived.decoupling_pct, 1)}%` : "n/v"}
          hint={d.derived.decoupling_reliability ?? undefined} />}
        {isRun && <Kpi label="Efficiency Factor" value={num(d.derived.efficiency_factor, 3)} hint={d.derived.ef_reliability ?? undefined} />}
      </div>

      {d.insights.length > 0 && (
        <div className="insights">
          {d.insights.map((i) => (
            <article key={i.title} className={`insight ${i.level}`}>
              <span className="insight-icon">
                {i.level === "positive" ? <IconCheck /> : i.level === "attention" ? <IconAlert /> : <IconInfo />}
              </span>
              <div>
                <h3>{i.title}</h3>
                <p>{i.text}</p>
                <span className="reliability">affidabilità {i.reliability}</span>
              </div>
            </article>
          ))}
        </div>
      )}

      {isRun && <TechniquePanel id={id} />}
      {isRun && <BriefingPanel id={id} />}

      {charts && (
        <>
          <div className="panel"><h2>Passo e frequenza cardiaca</h2><Chart option={charts.paceHr} height={320} /></div>
          {charts.altitude && <div className="panel"><h2>Altimetria</h2><Chart option={charts.altitude} height={160} /></div>}
          <div className="grid2">
            {charts.zones && <div className="panel"><h2>Tempo nelle zone FC</h2><Chart option={charts.zones} height={220} /></div>}
            <div className="panel"><h2>Potenza e cadenza</h2><Chart option={charts.powerCad} height={220} /></div>
          </div>
          <div className="panel">
            <h2>Dinamiche di corsa</h2>
            <p className="muted small">Dipendono dal passo: confrontale tra corse a ritmo simile.</p>
            <Chart option={charts.dynamics} height={220} />
          </div>
        </>
      )}

      {d.planned && (
        <div className="panel">
          <h2>Pianificato vs eseguito · {d.planned.name}</h2>
          <table>
            <thead><tr><th>Segmento</th><th>Target</th><th className="band-col">Dove sei finito</th><th>Eseguito</th><th>FC</th><th>Esito</th><th>Durata</th></tr></thead>
            <tbody>
              {d.planned.rows.map((r, idx) => (
                <tr key={idx}>
                  <td>{r.segment}{r.lap_number > 1 ? ` #${r.lap_number}` : ""}</td>
                  <td>{r.target}</td>
                  <td className="band-col">
                    {r.target_low != null && r.target_high != null && (r.target_type === "SPEED" || r.target_type === "HEART_RATE") && (
                      <TargetBand low={r.target_low} high={r.target_high} ok={r.status === "in_target"}
                        actual={r.target_type === "SPEED" ? r.actual_speed_ms : r.actual_hr} />
                    )}
                  </td>
                  <td>{r.actual_pace ?? "—"}</td>
                  <td>{r.actual_hr ?? "—"}</td>
                  <td>
                    <span className={`badge ${STATUS[r.status]?.cls ?? "neutral"}`}>
                      {STATUS[r.status]?.label ?? r.status}
                      {r.deviation_pct ? ` ${r.deviation_pct > 0 ? "+" : ""}${num(r.deviation_pct, 1)}%` : ""}
                    </span>
                  </td>
                  <td>{r.duration_completion != null ? `${Math.round(r.duration_completion * 100)}%` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.planned.missing_steps.length > 0 && (
            <p className="muted small">Step non eseguiti: {d.planned.missing_steps.length}</p>
          )}
        </div>
      )}

      {d.laps.length > 0 && (
        <div className="panel">
          <h2>Lap</h2>
          <table>
            <thead><tr><th>#</th><th>Distanza</th><th>Tempo</th><th>Passo</th><th>FC</th><th>Potenza</th><th>Cadenza</th></tr></thead>
            <tbody>
              {d.laps.map((l) => (
                <tr key={l.n}>
                  <td>{l.n}</td>
                  <td>{num(l.distance_m != null ? l.distance_m / 1000 : null, 2, "km")}</td>
                  <td>{duration(l.duration_s)}</td>
                  <td>{l.pace ?? "—"}</td>
                  <td>{l.avg_hr ?? "—"}</td>
                  <td>{num(l.avg_power_w, 0, "W")}</td>
                  <td>{l.avg_cadence_spm ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {isRun && <div className="panel">
        <h2>Dinamiche medie</h2>
        <div className="kpis compact">
          <Kpi label="Cadenza" value={num(sm.avg_cadence_spm, 0, "passi/min")} />
          <Kpi label="Lunghezza passo" value={num(sm.avg_stride_cm, 0, "cm")} />
          <Kpi label="Contatto al suolo" value={num(sm.avg_gct_ms, 0, "ms")} hint={sm.avg_gct_balance_pct ? `bilanciamento ${num(sm.avg_gct_balance_pct, 1)}% sx` : undefined} />
          <Kpi label="Oscillazione verticale" value={num(sm.avg_vertical_oscillation_cm, 1, "cm")} />
          <Kpi label="Rapporto verticale" value={num(sm.avg_vertical_ratio_pct, 1, "%")} />
          <Kpi label="Potenza" value={num(sm.avg_power_w, 0, "W")} hint="algoritmo Garmin: solo trend" />
        </div>
      </div>}
    </section>
  );
}
