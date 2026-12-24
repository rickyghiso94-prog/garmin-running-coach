import { useEffect, useState } from "react";
import {
  api, type Choice, type Diary, type Evaluation, type GarminReco, type OverrideItem, type Planned, type SessionType,
} from "../api";
import { CopyBox, copyText } from "../components/CopyBox";
import { IconAlert, IconCheck, IconInfo } from "../components/Icons";

const TYPES: { id: SessionType; label: string }[] = [
  { id: "facile", label: "Facile" }, { id: "recupero", label: "Recupero" }, { id: "lungo", label: "Lungo" },
  { id: "medio", label: "Medio / RM" }, { id: "soglia", label: "Soglia" }, { id: "ripetute", label: "Ripetute" },
  { id: "gara", label: "Gara / test" }, { id: "riposo", label: "Riposo" },
];
const HARD = new Set<SessionType>(["medio", "soglia", "ripetute", "gara"]);
const DECISION_CLS = { as_planned: "ok", reduce: "watch", easy: "watch", rest: "attention" } as const;
const CHOICE_LABEL = { planned: "Come previsto", alternative: "Alternativa", rest: "Riposo" };
const EMPTY_DIARY: Diary = {
  energy: null, soreness: null, pain_level: null, pain_area: null, illness: false, motivation: null, sleep_quality: null, notes: null,
};
const todayIso = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

function Scale({ label, value, min, max, onChange, hint }: {
  label: string; value: number | null; min: number; max: number; onChange: (v: number | null) => void; hint?: string;
}) {
  const values = Array.from({ length: max - min + 1 }, (_, i) => min + i);
  return (
    <div className="scale">
      <span className="kpi-label">{label}{hint && <em className="muted"> · {hint}</em>}</span>
      <div className="scale-row">
        {values.map((v) => (
          <button key={v} type="button" className={v === value ? "scale-btn on" : "scale-btn"}
            onClick={() => onChange(v === value ? null : v)}>{v}</button>
        ))}
      </div>
    </div>
  );
}

function DiaryForm({ onSaved }: { onSaved: (d: Diary) => void }) {
  const [d, setD] = useState<Diary>(EMPTY_DIARY);
  const [state, setState] = useState<"idle" | "saving" | "saved" | string>("idle");
  useEffect(() => {
    api.diary(1).then((r) => { const t = r.items.find((x) => x.day === todayIso()); if (t) { setD(t); onSaved(t); } })
      .catch(() => undefined);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const set = (k: keyof Diary) => (v: unknown) => { setD((x) => ({ ...x, [k]: v })); setState("idle"); };
  const save = () => {
    setState("saving");
    api.saveDiary(todayIso(), d).then((r) => { setD(r); setState("saved"); onSaved(r); }).catch((e) => setState(String(e)));
  };
  return (
    <div className="panel">
      <h2>Come ti senti oggi</h2>
      <p className="muted small">Venti secondi: entra nella valutazione di oggi e nel briefing settimanale.</p>
      <div className="diary-grid">
        <Scale label="Energia" hint="1 a terra · 5 ottima" value={d.energy} min={1} max={5} onChange={set("energy")} />
        <Scale label="Sonno percepito" hint="1-5" value={d.sleep_quality} min={1} max={5} onChange={set("sleep_quality")} />
        <Scale label="Indolenzimento muscolare" hint="0-10" value={d.soreness} min={0} max={10} onChange={set("soreness")} />
        <Scale label="Dolore localizzato" hint="0 nessuno · 10 forte" value={d.pain_level} min={0} max={10} onChange={set("pain_level")} />
      </div>
      <div className="diary-row">
        {(d.pain_level ?? 0) > 0 && (
          <label className="field">Dove<input value={d.pain_area ?? ""} maxLength={80} placeholder="es. polpaccio sinistro"
            onChange={(e) => set("pain_area")(e.target.value || null)} /></label>
        )}
        <label className="check"><input type="checkbox" checked={!!d.illness} onChange={(e) => set("illness")(e.target.checked)} />
          Sintomi di malattia (febbre, gola, raffreddore…)</label>
      </div>
      <label className="field">Note<textarea rows={2} maxLength={2000} value={d.notes ?? ""} placeholder="facoltative"
        onChange={(e) => set("notes")(e.target.value || null)} /></label>
      <div className="actions">
        <button className="btn" onClick={save} disabled={state === "saving"}>{state === "saving" ? "Salvo…" : "Salva diario"}</button>
        {state === "saved" && <span className="ok-text small">Salvato</span>}
        {state !== "idle" && state !== "saving" && state !== "saved" && <span className="error small">{state}</span>}
      </div>
    </div>
  );
}

function HowToWatch() {
  return (
    <details className="howto-box">
      <summary>Come metterlo sull'orologio senza cavo</summary>
      <ol className="small">
        <li><strong>Dall'app Garmin Connect sul telefono</strong> (2 minuti, via Bluetooth): Allenamento → Allenamenti →
          Crea allenamento → Corsa. Aggiungi gli step come nella tabella (durata o distanza e target FC o passo), salva e
          tocca "Invia al dispositivo". Sull'orologio: Corsa → menu → Allenamenti → I miei allenamenti.</li>
        <li><strong>Direttamente sull'orologio, per le ripetute</strong>: Corsa → menu → Allenamenti → Intervalli → modifica
          ripetizione (distanza o tempo), recupero e numero di ripetute. L'orologio vibra a ogni cambio. Per il passo
          imposta un avviso: Corsa → impostazioni → Avvisi → Passo.</li>
        <li><strong>Una volta sola, da subito</strong>: crea in Connect 3-4 allenamenti "di riserva" (Facile 40' Z2,
          Lungo ridotto, Ripetute ridotte). Il giorno che servono li scegli dall'orologio senza toccare il telefono.</li>
      </ol>
      <p className="muted small">La seduta di Garmin Coach va semplicemente saltata: il piano si riallinea da solo.</p>
    </details>
  );
}

function Result({ ev, briefing, demo, onChoose, saved }: {
  ev: Evaluation; briefing: string; demo: boolean; onChoose: (c: Choice) => void; saved: Choice | undefined;
}) {
  const cls = DECISION_CLS[ev.decision];
  return (
    <div className={`readiness ${cls === "ok" ? "green" : cls === "watch" ? "yellow" : "red"}`}>
      <div className="readiness-head">
        <span className="readiness-dot" />
        <div>
          <span className="kpi-label">Valutazione di oggi</span>
          <h2>{ev.label}</h2>
          <p>{ev.summary}</p>
        </div>
      </div>
      {ev.reasons.length > 0 && (
        <div className="signals">
          {ev.reasons.map((r) => (
            <div key={r} className={`signal ${ev.red_flag ? "attention" : "watch"}`}>
              <span className="signal-icon">{ev.red_flag ? <IconAlert /> : <IconInfo />}</span>
              <div><p>{r}</p></div>
            </div>
          ))}
        </div>
      )}
      {ev.alternative && (
        <div className="panel inner">
          <h2>Alternativa: {ev.alternative_note}</h2>
          <table className="steps-table">
            <thead><tr><th>Step</th><th>Durata</th><th>Target</th></tr></thead>
            <tbody>{ev.alternative.map((s, i) => <tr key={i}><td>{s.step}</td><td>{s.duration}</td><td>{s.target}</td></tr>)}</tbody>
          </table>
          <HowToWatch />
        </div>
      )}
      <div className="actions choice">
        <span className="muted small">Cosa fai?</span>
        {(["planned", "alternative", "rest"] as const).filter((c) => c !== "alternative" || ev.alternative).map((c) => (
          <button key={c} className={saved === c ? "btn primary" : "btn"} onClick={() => onChoose(c)}>
            {saved === c && <IconCheck />}{CHOICE_LABEL[c]}
          </button>
        ))}
      </div>
      <details className="howto-box">
        <summary>Seconda opinione dal coach Claude</summary>
        {demo && <p className="warn-text small">Briefing di DATI SINTETICI.</p>}
        <CopyBox text={briefing} label="Copia briefing" extra={
          <button className="btn" onClick={async () => { await copyText(briefing); window.open("https://claude.ai/projects", "_blank", "noopener,noreferrer"); }}>
            Copia e apri Claude</button>} />
      </details>
      <p className="muted small">{ev.disclaimer}</p>
    </div>
  );
}

function History({ items, onPatch }: { items: OverrideItem[]; onPatch: (id: number, notes: string) => void }) {
  if (!items.length) return null;
  return (
    <div className="panel">
      <h2>Decisioni recenti</h2>
      <div className="history">
        {items.map((o) => (
          <div key={o.id} className="history-row">
            <div>
              <strong>{new Date(o.day).toLocaleDateString("it-IT", { weekday: "short", day: "numeric", month: "short" })}</strong>
              <span className="muted small"> · previsto {TYPES.find((t) => t.id === o.planned.type)?.label ?? o.planned.type}</span>
            </div>
            <span className={`tag ${DECISION_CLS[o.decision]}`}>{o.label}</span>
            <span className="small">{o.choice ? `→ ${CHOICE_LABEL[o.choice]}` : "scelta non registrata"}</span>
            <span className="muted small">{o.runs.length ? o.runs.map((r) => `${r.km.toLocaleString("it-IT")} km`).join(", ") : "nessuna corsa"}</span>
            <input className="outcome" defaultValue={o.outcome_notes ?? ""} placeholder="Com'è andata?" maxLength={2000}
              onBlur={(e) => e.target.value !== (o.outcome_notes ?? "") && onPatch(o.id, e.target.value)} />
          </div>
        ))}
      </div>
    </div>
  );
}

export function Override() {
  const [planned, setPlanned] = useState<Planned>({ type: "ripetute", duration_min: 60 });
  const [garmin, setGarmin] = useState<GarminReco>({});
  const [result, setResult] = useState<{ evaluation: Evaluation; briefing: string; demo: boolean } | null>(null);
  const [chosen, setChosen] = useState<Choice | undefined>();
  const [history, setHistory] = useState<OverrideItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadHistory = () => api.overrides().then((r) => setHistory(r.items)).catch(() => undefined);
  useEffect(() => { loadHistory(); }, []);

  const g = garmin.readiness != null || garmin.advice ? garmin : null;
  const evaluate = () => {
    setBusy(true); setError(null); setChosen(undefined); setSavedId(null);
    api.evaluateOverride(planned, g).then(setResult).catch((e) => setError(String(e))).finally(() => setBusy(false));
  };
  const [savedId, setSavedId] = useState<number | null>(null);
  // La prima scelta salva la decisione; le successive la correggono, senza duplicati.
  const choose = (c: Choice) => {
    const req = savedId ? api.patchOverride(savedId, { choice: c }) : api.saveOverride(planned, g, c);
    req.then((o) => { setSavedId(o.id); setChosen(c); loadHistory(); }).catch((e) => setError(String(e)));
  };
  const upd = (k: keyof Planned) => (v: unknown) => { setPlanned((p) => ({ ...p, [k]: v })); setResult(null); };
  const num = (s: string) => (s === "" ? null : Number(s));

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Training Override</h1>
          <p className="muted">La seduta di Garmin Coach di oggi è giusta per come stai? L'app valuta, tu decidi.</p>
        </div>
      </header>
      <DiaryForm onSaved={() => setResult(null)} />

      <div className="panel">
        <h2>Seduta prevista oggi da Garmin Coach</h2>
        <div className="chips wrap">
          {TYPES.map((t) => <button key={t.id} className={planned.type === t.id ? "chip on" : "chip"} onClick={() => upd("type")(t.id)}>{t.label}</button>)}
        </div>
        {planned.type !== "riposo" && (
          <div className="form-row">
            <label className="field">Durata totale (min)<input type="number" min={5} max={400} value={planned.duration_min ?? ""}
              onChange={(e) => upd("duration_min")(num(e.target.value))} /></label>
            {HARD.has(planned.type) && (<>
              <label className="field">Ripetute<input type="number" min={1} max={50} value={planned.reps ?? ""}
                onChange={(e) => upd("reps")(num(e.target.value))} /></label>
              <label className="field">Ognuna<input value={planned.rep_desc ?? ""} maxLength={60} placeholder="es. 1000 m a 4:30"
                onChange={(e) => upd("rep_desc")(e.target.value || null)} /></label>
              <label className="field">Recupero<input value={planned.rec_desc ?? ""} maxLength={60} placeholder="es. 2' corsa lenta"
                onChange={(e) => upd("rec_desc")(e.target.value || null)} /></label>
            </>)}
          </div>
        )}
        <h2 className="sub">Cosa dice Garmin <span className="muted small">(facoltativo: non è leggibile via API, lo inserisci tu)</span></h2>
        <div className="form-row">
          <label className="field">Training Readiness (0-100)<input type="number" min={0} max={100} value={garmin.readiness ?? ""}
            onChange={(e) => { setGarmin((x) => ({ ...x, readiness: num(e.target.value) })); setResult(null); }} /></label>
          <div className="field">Consiglio
            <div className="chips">
              {([["ok", "Pronto"], ["moderate", "Moderato"], ["recover", "Recupero"]] as const).map(([id, label]) => (
                <button key={id} className={garmin.advice === id ? "chip on" : "chip"}
                  onClick={() => { setGarmin((x) => ({ ...x, advice: x.advice === id ? null : id })); setResult(null); }}>{label}</button>
              ))}
            </div>
          </div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={evaluate} disabled={busy}>{busy ? "Valuto…" : "Valuta la seduta"}</button>
        </div>
        {error && <p className="error">Errore: {error}</p>}
      </div>

      {result && <Result ev={result.evaluation} briefing={result.briefing} demo={result.demo} onChoose={choose} saved={chosen} />}
      <History items={history} onPatch={(id, notes) => api.patchOverride(id, { outcome_notes: notes || null }).then(loadHistory)} />
    </section>
  );
}
