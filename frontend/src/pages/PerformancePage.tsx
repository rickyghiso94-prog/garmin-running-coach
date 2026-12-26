import { useEffect, useMemo, useState } from "react";
import { api, type PaceBand, type Performance } from "../api";
import { Chart, type ChartOption } from "../components/Chart";
import { AXIS, COLORS, LEGEND, dayLabel } from "../components/chartStyle";

const RANGES = [90, 180, 365];

function loadOption(p: Performance): ChartOption {
  const l = p.load;
  return {
    tooltip: { trigger: "axis" },
    legend: { ...LEGEND, data: ["Forma di fondo (CTL)", "Fatica (ATL)", "Forma (TSB)"] },
    grid: { left: 44, right: 16, top: 36, bottom: 50 },
    xAxis: { type: "category", data: l.map((d) => dayLabel(d.day)), ...AXIS },
    yAxis: { type: "value", ...AXIS },
    dataZoom: [{ type: "inside" }, { type: "slider", height: 14, bottom: 6 }],
    series: [
      { name: "Forma (TSB)", type: "bar", data: l.map((d) => ({ value: d.tsb, itemStyle: { color: d.tsb >= 0 ? "rgba(52,211,153,0.55)" : "rgba(244,63,94,0.45)" } })), barMaxWidth: 4 },
      { name: "Forma di fondo (CTL)", type: "line", data: l.map((d) => d.ctl), showSymbol: false, smooth: true, lineStyle: { width: 2.5 }, color: COLORS.blue,
        areaStyle: { color: "rgba(96,165,250,0.08)" } },
      { name: "Fatica (ATL)", type: "line", data: l.map((d) => d.atl), showSymbol: false, smooth: true, lineStyle: { width: 1.5 }, color: COLORS.accent },
    ],
  };
}

function weeksOption(p: Performance): ChartOption {
  const w = p.weeks;
  return {
    tooltip: { trigger: "axis" },
    legend: { ...LEGEND, data: ["Km corsa", "Lungo più lungo", "Carico"] },
    grid: { left: 44, right: 44, top: 36, bottom: 28 },
    xAxis: { type: "category", data: w.map((d) => dayLabel(d.week)), ...AXIS },
    yAxis: [{ type: "value", name: "km", ...AXIS }, { type: "value", name: "carico", ...AXIS, splitLine: { show: false } }],
    series: [
      { name: "Km corsa", type: "bar", data: w.map((d) => d.km), color: COLORS.accent, barMaxWidth: 18, itemStyle: { borderRadius: [4, 4, 0, 0] } },
      { name: "Lungo più lungo", type: "line", data: w.map((d) => d.longest_km || null), color: COLORS.yellow, showSymbol: true, symbolSize: 5 },
      { name: "Carico", type: "line", yAxisIndex: 1, data: w.map((d) => d.load), color: COLORS.blue, showSymbol: false },
    ],
  };
}

function intensityOption(p: Performance): ChartOption {
  const w = p.weeks;
  const s = (name: string, key: "z_low_pct" | "z_mid_pct" | "z_high_pct", color: string) =>
    ({ name, type: "bar", stack: "z", data: w.map((d) => d[key]), color, barMaxWidth: 18 });
  return {
    tooltip: { trigger: "axis", valueFormatter: (v: unknown) => (v == null ? "—" : `${v}%`) },
    legend: { ...LEGEND, data: ["Facile Z1-Z2", "Medio Z3", "Duro Z4-Z5"] },
    grid: { left: 44, right: 16, top: 36, bottom: 28 },
    xAxis: { type: "category", data: w.map((d) => dayLabel(d.week)), ...AXIS },
    yAxis: { type: "value", max: 100, name: "%", ...AXIS },
    series: [s("Facile Z1-Z2", "z_low_pct", COLORS.green), s("Medio Z3", "z_mid_pct", COLORS.z3), s("Duro Z4-Z5", "z_high_pct", COLORS.z5)],
  };
}

function efficiencyOption(p: Performance): ChartOption {
  const w = p.weeks;
  return {
    tooltip: { trigger: "axis" },
    legend: { ...LEGEND, data: ["EF corse facili", "Cadenza", "Contatto al suolo"] },
    grid: { left: 50, right: 96, top: 36, bottom: 28 },
    xAxis: { type: "category", data: w.map((d) => dayLabel(d.week)), ...AXIS },
    yAxis: [
      { type: "value", name: "EF", scale: true, ...AXIS },
      { type: "value", name: "passi/min", scale: true, ...AXIS, splitLine: { show: false },
        axisLabel: { color: COLORS.violet } },
      { type: "value", name: "ms", scale: true, offset: 46, position: "right", ...AXIS, splitLine: { show: false },
        axisLabel: { color: COLORS.yellow } },
    ],
    series: [
      { name: "EF corse facili", type: "line", data: w.map((d) => d.ef_easy), color: COLORS.green, connectNulls: true, lineStyle: { width: 2.5 }, symbolSize: 5 },
      { name: "Cadenza", type: "line", yAxisIndex: 1, data: w.map((d) => d.cadence_easy), color: COLORS.violet, connectNulls: true, symbolSize: 4 },
      { name: "Contatto al suolo", type: "line", yAxisIndex: 2, data: w.map((d) => d.gct_easy), color: COLORS.yellow, connectNulls: true, symbolSize: 4 },
    ],
  };
}

function bandOption(b: PaceBand): ChartOption {
  const pts = b.points;
  // Settimane a bassa affidabilità: punto vuoto e sbiadito.
  const val = (v: number | null | undefined, low: boolean, color: string) =>
    v == null ? null : { value: v, itemStyle: low ? { color: "transparent", borderColor: color, opacity: 0.6 } : { color } };
  const series = (name: string, key: "cadence_spm" | "gct_ms" | "vr_pct", axis: number, color: string) => ({
    name, type: "line", yAxisIndex: axis, color, connectNulls: true, symbolSize: 6,
    data: pts.map((p) => val(p[key], p.reliability === "bassa", color)),
  });
  return {
    tooltip: {
      trigger: "axis",
      formatter: (items: unknown) => {
        const arr = items as { dataIndex: number; seriesName: string; value: number | null; marker: string }[];
        if (!arr.length) return "";
        const p = pts[arr[0].dataIndex];
        const head = `${dayLabel(p.week)}${p.minutes ? ` · ${p.minutes}' in ${p.runs} corse` : " · nessun tratto"}`;
        const warn = p.reliability === "bassa" ? "<br/><i>bassa affidabilità: pochi minuti</i>" : "";
        return [head, ...arr.filter((i) => i.value != null).map((i) => `${i.marker}${i.seriesName}: ${String(i.value).replace(".", ",")}`)].join("<br/>") + warn;
      },
    },
    legend: { ...LEGEND, data: ["Cadenza", "Contatto al suolo", "Rapporto verticale"] },
    grid: { left: 50, right: 96, top: 36, bottom: 28 },
    xAxis: { type: "category", data: pts.map((p) => dayLabel(p.week)), ...AXIS },
    yAxis: [
      { type: "value", name: "passi/min", scale: true, ...AXIS, axisLabel: { color: COLORS.violet } },
      { type: "value", name: "ms", scale: true, ...AXIS, splitLine: { show: false }, axisLabel: { color: COLORS.yellow } },
      { type: "value", name: "%", scale: true, offset: 46, position: "right", ...AXIS, splitLine: { show: false },
        axisLabel: { color: COLORS.blue } },
    ],
    series: [
      series("Cadenza", "cadence_spm", 0, COLORS.violet),
      series("Contatto al suolo", "gct_ms", 1, COLORS.yellow),
      series("Rapporto verticale", "vr_pct", 2, COLORS.blue),
    ],
  };
}

function paceLabel(s: number): string {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}/km`;
}

function vo2Option(p: Performance): ChartOption {
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 44, right: 16, top: 20, bottom: 28 },
    xAxis: { type: "category", data: p.vo2max.map((d) => dayLabel(d.day)), ...AXIS },
    yAxis: { type: "value", scale: true, ...AXIS },
    series: [{ name: "VO2 max", type: "line", data: p.vo2max.map((d) => d.vo2max), color: COLORS.accent, symbolSize: 5 }],
  };
}

export function PerformancePage() {
  const [days, setDays] = useState(180);
  const [p, setP] = useState<Performance | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [bandKey, setBandKey] = useState("gara");

  useEffect(() => {
    api.performance(days).then(setP).catch((e) => setError(String(e)));
  }, [days]);

  const charts = useMemo(() => p && ({
    load: loadOption(p), weeks: weeksOption(p), intensity: intensityOption(p), eff: efficiencyOption(p), vo2: vo2Option(p),
  }), [p]);
  const last = p?.load[p.load.length - 1];
  const band = p?.dynamics_by_pace.bands.find((b) => b.key === bandKey);
  const bandChart = useMemo(() => band && bandOption(band), [band]);

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Performance</h1>
          <p className="muted">Carico, distribuzione dell'intensità ed efficienza nel tempo.</p>
        </div>
        <div className="chips">
          {RANGES.map((r) => <button key={r} className={r === days ? "chip on" : "chip"} onClick={() => setDays(r)}>{r} giorni</button>)}
        </div>
      </header>
      {error && <p className="error">Errore: {error}</p>}
      {!p && !error && <div className="skeleton" />}
      {p && last && (
        <div className="kpis">
          <div className="kpi"><span className="kpi-label">Forma di fondo (CTL)</span><span className="kpi-value">{Math.round(last.ctl)}</span><span className="kpi-hint">media pesata 42 giorni</span></div>
          <div className="kpi"><span className="kpi-label">Fatica (ATL)</span><span className="kpi-value">{Math.round(last.atl)}</span><span className="kpi-hint">media pesata 7 giorni</span></div>
          <div className="kpi"><span className="kpi-label">Forma (TSB)</span><span className="kpi-value">{last.tsb > 0 ? "+" : ""}{Math.round(last.tsb)}</span><span className="kpi-hint">{last.tsb >= 0 ? "fresco" : "carico in corso"}</span></div>
          <div className="kpi"><span className="kpi-label">Acuto / cronico</span><span className="kpi-value">{last.acwr?.toFixed(2).replace(".", ",") ?? "—"}</span><span className="kpi-hint">prudenza sopra 1,3</span></div>
          {p.vo2max.length > 0 && <div className="kpi"><span className="kpi-label">VO2 max (Garmin)</span><span className="kpi-value">{p.vo2max[p.vo2max.length - 1].vo2max.toFixed(1).replace(".", ",")}</span><span className="kpi-hint">ultimo valore</span></div>}
        </div>
      )}
      {charts && (
        <>
          <div className="panel">
            <h2>Carico: forma di fondo, fatica e forma</h2>
            <p className="muted small">{p!.notes[0]}</p>
            <Chart option={charts.load} height={300} />
          </div>
          <div className="grid2">
            <div className="panel"><h2>Volume settimanale</h2><Chart option={charts.weeks} height={240} /></div>
            <div className="panel">
              <h2>Distribuzione dell'intensità</h2>
              <p className="muted small">In preparazione maratona di solito circa 80% facile e 20% medio-duro.</p>
              <Chart option={charts.intensity} height={216} />
            </div>
          </div>
          <div className="grid2">
            <div className="panel">
              <h2>Efficienza e tecnica nelle corse facili</h2>
              <p className="muted small">{p!.notes[1]} EF che sale = più veloce a parità di FC.</p>
              <Chart option={charts.eff} height={220} />
            </div>
            {p!.vo2max.length > 0 && <div className="panel"><h2>VO2 max stimato da Garmin</h2><Chart option={charts.vo2} height={244} /></div>}
          </div>
          <div className="panel">
            <h2>Tecnica per fascia di ritmo</h2>
            <p className="muted small">
              {p!.notes[2]}
              {p!.dynamics_by_pace.race_pace_s_km && ` Passo gara: ${paceLabel(p!.dynamics_by_pace.race_pace_s_km)}.`}
              {" "}Punti vuoti = bassa affidabilità. A parità di fascia: cadenza che sale, contatto e rapporto verticale che scendono = tecnica più economica.
            </p>
            <div className="chips">
              {p!.dynamics_by_pace.bands.map((b) => (
                <button key={b.key} className={b.key === bandKey ? "chip on" : "chip"} onClick={() => setBandKey(b.key)} title={b.label}>
                  {b.label.split(" (")[0]} · {b.minutes}'
                </button>
              ))}
            </div>
            {band && band.minutes > 0 && bandChart
              ? <Chart option={bandChart} height={240} />
              : <p className="muted">Nessun tratto in questa fascia nel periodo.</p>}
          </div>
        </>
      )}
    </section>
  );
}
