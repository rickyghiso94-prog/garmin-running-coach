import { useEffect, useState } from "react";
import { api, type TechMetric, type Technique } from "../api";
import { IconAlert, IconCheck, IconInfo } from "./Icons";

const BAND_CLS = ["good", "good", "mid", "warn", "bad"]; // indice fascia Garmin → colore
const LEVEL: Record<string, { cls: string; label: string }> = {
  ok: { cls: "positive", label: "bene" },
  watch: { cls: "watch", label: "da lavorare" },
  attention: { cls: "attention", label: "da non ignorare" },
  info: { cls: "info", label: "da sapere" },
};

const fmt = (v: number, digits: number) => v.toLocaleString("it-IT", { maximumFractionDigits: digits, minimumFractionDigits: digits });

/** Verde se la variazione va nella direzione buona, arancio se no, neutro se la metrica non ha un verso. */
function trendCls(m: TechMetric, pct: number | null, threshold = 2): string {
  if (pct == null || Math.abs(pct) < threshold || (m.better !== "higher" && m.better !== "lower")) return "neutral";
  return (m.better === "higher") === pct > 0 ? "good" : "warn";
}

function signed(v: number | null, unit = "%"): string {
  if (v == null) return "—";
  return `${v > 0 ? "+" : ""}${fmt(v, 1)}${unit}`;
}

function MetricCard({ m }: { m: TechMetric }) {
  const [open, setOpen] = useState(false);
  const d = m.digits;
  const balance = m.key === "gct_balance_pct";
  return (
    <article className="tech-card">
      <header>
        <span className="muted small">{m.name}</span>
        <strong>{fmt(m.value, d)} <small>{balance ? `/ ${fmt(100 - m.value, d)} %` : m.unit}</small></strong>
      </header>
      <div className="tech-rows">
        {m.band && <div><span>Fasce Garmin</span><span className={`badge ${BAND_CLS[m.band.index]}`}>{m.band.label}</span></div>}
        <div>
          <span>Vs il tuo solito</span>
          {balance
            ? <span className="badge neutral">{m.baseline != null ? `${fmt(m.baseline, 1)}% sx` : "—"}</span>
            : <span className={`badge ${trendCls(m, m.vs_baseline_pct)}`}>{signed(m.vs_baseline_pct)}</span>}
        </div>
        <div>
          <span>Con la fatica</span>
          {balance
            ? <span className="badge neutral">{signed(m.fatigue_pct, " pt")}</span>
            : <span className={`badge ${trendCls(m, m.fatigue_pct, 3)}`}>{signed(m.fatigue_pct)}</span>}
        </div>
      </div>
      <button className="link-btn small" onClick={() => setOpen(!open)}>{open ? "Chiudi" : "Cosa significa e perché conta"}</button>
      {open && (
        <div className="tech-why small">
          <p><strong>Cos'è.</strong> {m.what}</p>
          <p><strong>Impatto.</strong> {m.why}</p>
        </div>
      )}
    </article>
  );
}

export function TechniquePanel({ id }: { id: number }) {
  const [t, setT] = useState<Technique | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setT(undefined);
    api.technique(id).then((r) => setT(r.technique)).catch((e) => setError(String(e.message ?? e)));
  }, [id]);

  if (error) return <div className="panel"><h2>Tecnica di corsa</h2><p className="error">{error}</p></div>;
  if (t === undefined) return <div className="panel"><h2>Tecnica di corsa</h2><p className="muted">Analisi in corso…</p></div>;
  if (t === null) return (
    <div className="panel"><h2>Tecnica di corsa</h2>
      <p className="muted">Dinamiche di corsa non disponibili per questa attività (serve la fascia HRM-Pro o il sensore al polso).</p>
    </div>
  );

  return (
    <div className="panel">
      <h2>Tecnica di corsa</h2>
      <p className="muted small">
        {t.reference
          ? `"Vs il tuo solito": confronto con ${t.reference.runs} corse tue allo stesso passo (${t.reference.pace}). `
          : "Storico insufficiente per il confronto allo stesso passo. "}
        {t.drift
          ? `"Con la fatica": ultimo terzo contro prima metà della corsa, solo nei tratti allo stesso passo${t.drift.comparable ? "" : " (passo un po' diverso: confronto meno pulito)"}.`
          : "\"Con la fatica\": serve una corsa di almeno 30' con tratti a passo costante."}
        {" "}Le fasce Garmin sono percentili di molti runner e dipendono dal passo: contano di più gli altri due confronti.
      </p>
      <div className="tech-grid">
        {t.metrics.map((m) => <MetricCard key={m.key} m={m} />)}
      </div>
      {t.findings.length > 0 && (
        <div className="insights tech-findings">
          {t.findings.map((f, i) => {
            const l = LEVEL[f.level] ?? LEVEL.info;
            return (
              <article key={i} className={`insight ${l.cls}`}>
                <span className="insight-icon">
                  {f.level === "ok" ? <IconCheck /> : f.level === "info" ? <IconInfo /> : <IconAlert />}
                </span>
                <div><p>{f.text}</p><span className="reliability">{l.label}</span></div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
