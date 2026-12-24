import { useEffect, useMemo, useState } from "react";
import { api, type Readiness, type RecoveryDay } from "../api";
import { Chart, type ChartOption } from "../components/Chart";
import { AXIS, COLORS, LEGEND, dayLabel } from "../components/chartStyle";
import { ReadinessCard } from "../components/ReadinessCard";

const RANGES = [30, 90, 180];

function hrvOption(s: RecoveryDay[]): ChartOption {
  const low = s.map((d) => d.hrv_low);
  const band = s.map((d) => (d.hrv_low != null && d.hrv_high != null ? d.hrv_high - d.hrv_low : null));
  return {
    tooltip: { trigger: "axis" },
    legend: { ...LEGEND, data: ["HRV notte", "Media 7 giorni", "Tua normalità"] },
    grid: { left: 44, right: 16, top: 36, bottom: 28 },
    xAxis: { type: "category", data: s.map((d) => dayLabel(d.day)), ...AXIS },
    yAxis: { type: "value", name: "ms", scale: true, ...AXIS },
    series: [
      { name: "base", type: "line", data: low, stack: "band", lineStyle: { opacity: 0 }, symbol: "none", tooltip: { show: false } },
      { name: "Tua normalità", type: "line", data: band, stack: "band", lineStyle: { opacity: 0 }, symbol: "none",
        areaStyle: { color: "rgba(52, 211, 153, 0.14)" }, color: COLORS.green, tooltip: { show: false } },
      { name: "HRV notte", type: "line", data: s.map((d) => d.hrv), showSymbol: true, symbolSize: 4, lineStyle: { opacity: 0 },
        color: COLORS.grey },
      { name: "Media 7 giorni", type: "line", data: s.map((d) => d.hrv_avg7), showSymbol: false, smooth: true,
        lineStyle: { width: 2.5 }, color: COLORS.green },
    ],
  };
}

function lineOption(
  s: RecoveryDay[],
  items: { name: string; key: keyof RecoveryDay; color: string; unit: string; bar?: boolean }[],
  sameAxis = false,
): ChartOption {
  const axisOf = (idx: number) => (sameAxis ? 0 : Math.min(idx, 1));
  return {
    tooltip: { trigger: "axis" },
    legend: { ...LEGEND, data: items.map((i) => i.name) },
    grid: { left: 44, right: 44, top: 36, bottom: 28 },
    xAxis: { type: "category", data: s.map((d) => dayLabel(d.day)), ...AXIS },
    yAxis: items.slice(0, sameAxis ? 1 : 2).map((i, idx) => ({ type: "value", name: i.unit, scale: !i.bar, ...AXIS,
      splitLine: { show: idx === 0, lineStyle: { color: "#222834" } } })),
    series: items.map((i, idx) => ({
      name: i.name, type: i.bar ? "bar" : "line", yAxisIndex: axisOf(idx), data: s.map((d) => d[i.key]),
      showSymbol: false, connectNulls: true, color: i.color, barMaxWidth: 10,
      ...(i.bar ? { itemStyle: { borderRadius: [3, 3, 0, 0] } } : { lineStyle: { width: 2 } }),
    })),
  };
}

export function Recovery() {
  const [days, setDays] = useState(90);
  const [data, setData] = useState<{ readiness: Readiness; series: RecoveryDay[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.recovery(days).then(setData).catch((e) => setError(String(e)));
  }, [days]);

  const charts = useMemo(() => {
    if (!data?.series.length) return null;
    const s = data.series;
    return {
      hrv: hrvOption(s),
      rhr: lineOption(s, [{ name: "FC a riposo", key: "resting_hr", color: COLORS.red, unit: "bpm" }]),
      sleep: lineOption(s, [
        { name: "Sonno", key: "sleep_h", color: COLORS.violet, unit: "ore", bar: true },
        { name: "Fabbisogno Garmin", key: "sleep_need_h", color: COLORS.grey, unit: "ore" },
      ], true),
      bb: lineOption(s, [
        { name: "Body Battery max", key: "body_battery_max", color: COLORS.blue, unit: "" },
        { name: "Stress medio", key: "stress", color: COLORS.yellow, unit: "" },
      ]),
    };
  }, [data]);

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Recupero</h1>
          <p className="muted">HRV, FC a riposo e sonno confrontati con la tua normalità, non con medie di popolazione.</p>
        </div>
        <div className="chips">
          {RANGES.map((r) => <button key={r} className={r === days ? "chip on" : "chip"} onClick={() => setDays(r)}>{r} giorni</button>)}
        </div>
      </header>
      {error && <p className="error">Errore: {error}</p>}
      {!data && !error && <div className="skeleton" />}
      {data && <ReadinessCard r={data.readiness} />}
      {data && !data.series.length && <p className="muted">Nessun dato di benessere: lancia una sincronizzazione.</p>}
      {charts && (
        <>
          <div className="panel">
            <h2>HRV notturna</h2>
            <p className="muted small">La linea verde è la media di 7 giorni; la fascia è la tua normalità (media dei 60 giorni precedenti ± 0,5 deviazioni standard). Conta la tendenza, non la singola notte.</p>
            <Chart option={charts.hrv} height={260} />
          </div>
          <div className="grid2">
            <div className="panel"><h2>FC a riposo</h2><Chart option={charts.rhr} height={220} /></div>
            <div className="panel"><h2>Sonno</h2><Chart option={charts.sleep} height={220} /></div>
          </div>
          <div className="panel"><h2>Body Battery e stress</h2><Chart option={charts.bb} height={220} /></div>
        </>
      )}
    </section>
  );
}
