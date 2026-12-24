import { useEffect, useState } from "react";
import { api, type HrZonesState } from "../api";
import { IconAlert, IconCheck } from "../components/Icons";
import { ZONE_COLORS } from "../components/ZoneBar";

const ZONES = ["Z1", "Z2", "Z3", "Z4", "Z5"];
const ZONE_NAMES = ["Recupero", "Aerobica facile", "Tempo", "Soglia", "VO2 max"];

function ranges(floors: number[] | null | undefined): string[] {
  if (!floors) return ZONES.map(() => "—");
  return floors.map((f, i) => (i < 4 ? `${f}–${floors[i + 1] - 1}` : `≥ ${f}`));
}

function dateIt(iso: string): string {
  return new Date(iso).toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" });
}

export function Settings() {
  const [state, setState] = useState<HrZonesState | null>(null);
  const [draft, setDraft] = useState<string[]>(["", "", "", "", ""]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.hrZones().then((s) => {
      setState(s);
      // La proposta precompila i campi solo se la stima è almeno di affidabilità media.
      const trusted = s.profile?.lthr && s.profile.lthr.reliability !== "bassa";
      const start = (trusted ? s.profile?.proposal?.floors : null) ?? s.effective;
      if (start) setDraft(start.map(String));
    }).catch((e) => setError(String(e)));
  }, []);

  const save = (floors: number[] | null) => {
    setSaving(true);
    setError(null);
    api.setHrZones(floors)
      .then((s) => {
        setState((prev) => ({ ...s, profile: prev?.profile }));
        setMessage(floors ? `Zone salvate: ricalcolato il tempo in zona di ${s.recomputed} attività.`
          : `Tornato alle zone Garmin: ricalcolate ${s.recomputed} attività.`);
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setSaving(false));
  };

  const p = state?.profile;
  const draftNums = draft.map((v) => Number(v));
  const draftValid = draftNums.every((n) => Number.isInteger(n) && n >= 60 && n <= 220)
    && draftNums.every((n, i) => i === 0 || n > draftNums[i - 1]);

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Impostazioni</h1>
          <p className="muted">Zone di frequenza cardiaca usate per il tempo in zona, gli insight e i briefing.</p>
        </div>
      </header>

      {error && <p className="error">Errore: {error}</p>}
      {!state && !error && <div className="skeleton" />}

      {state && (
        <>
          <div className="est-grid">
            <div className="est">
              <span className="kpi-label">FC massima osservata</span>
              <strong>{p?.max_hr ? `${p.max_hr.bpm} bpm` : "—"}</strong>
              <span className="muted small">
                {p?.max_hr ? `media di 30" più alta, ${dateIt(p.max_hr.date)}; ${p.max_hr.confirmed_by} altre corse entro 3 bpm` : "dati insufficienti"}
              </span>
            </div>
            <div className="est">
              <span className="kpi-label">FC di soglia stimata (LTHR)</span>
              <strong>{p?.lthr ? `${p.lthr.bpm} bpm` : "—"}</strong>
              <span className="muted small">
                {p?.lthr ? `migliore media di 20' a ritmo costante, ${dateIt(p.lthr.date)} · affidabilità ${p.lthr.reliability}` : "nessun tratto di 20' a ritmo costante"}
              </span>
            </div>
            <div className="est">
              <span className="kpi-label">Corse facili con oltre il 20% in Z3+</span>
              <strong>
                {p?.easy_check ? `${p.easy_check.over_with_current ?? "—"} → ${p.easy_check.over_with_proposal}` : "—"}
              </strong>
              <span className="muted small">
                {p?.easy_check ? `su ${p.easy_check.easy_runs}: con le zone Garmin → con la proposta` : "—"}
              </span>
            </div>
          </div>

          {p && !p.lthr && (
            <div className="note warn">
              <IconAlert />
              <p>Non c'è nessun tratto di almeno 20' a ritmo costante da cui stimare la soglia (le ripetute non valgono).
                Fai un test della soglia (vedi sotto) e poi inserisci le zone a mano.</p>
            </div>
          )}

          {p?.lthr && (
            <div className={`note ${p.lthr.reliability === "bassa" ? "warn" : ""}`}>
              <IconAlert />
              <p>
                {p.lthr.from_hard_session
                  ? `La stima viene dalla migliore di ${p.lthr.hard_sessions} sedute intense con almeno 20' a ritmo costante (tempo, soglia, gare o RPE alto). È valida solo se quella seduta conteneva uno sforzo massimale di 20-30 minuti.`
                  : "Nessuna seduta intensa con almeno 20' a ritmo costante negli ultimi 12 mesi: la stima viene da corse non massimali e quasi certamente sottostima la soglia. Fai un test (vedi sotto) prima di usare queste zone."}
                {" "}Analizzate {p.runs_analysed} corse degli ultimi {p.days} giorni.
              </p>
            </div>
          )}

          <div className="panel">
            <h2>Confronto delle zone (bpm)</h2>
            <table className="zones-table">
              <thead>
                <tr><th>Zona</th><th>Garmin</th><th>Proposta (Friel)</th><th>In uso</th></tr>
              </thead>
              <tbody>
                {ZONES.map((z, i) => (
                  <tr key={z}>
                    <td><span className="zone-dot" style={{ background: ZONE_COLORS[z] }} />{z} <span className="muted small">{ZONE_NAMES[i]}</span></td>
                    <td>{ranges(state.garmin)[i]}{p?.garmin_pct_of_lthr && <span className="muted small"> · {p.garmin_pct_of_lthr[i]}%</span>}</td>
                    <td>{ranges(p?.proposal?.floors)[i]}</td>
                    <td><strong>{ranges(state.effective)[i]}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="muted small">
              Zone in uso: <strong>{state.source === "garmin" ? "quelle di Garmin" : "personalizzate"}</strong>.
              Friel: Z2 85-89%, Z3 90-94%, Z4 95-99%, Z5 ≥100% della LTHR. Le % nella colonna Garmin sono rispetto alla LTHR stimata.
            </p>
          </div>

          <div className="panel">
            <h2>Soglie da usare (inizio di ogni zona)</h2>
            <div className="floors">
              {ZONES.map((z, i) => (
                <label key={z} className="floor">
                  <span><span className="zone-dot" style={{ background: ZONE_COLORS[z] }} />{z}</span>
                  <input inputMode="numeric" value={draft[i]}
                    onChange={(e) => setDraft(draft.map((v, j) => (j === i ? e.target.value.replace(/\D/g, "") : v)))} />
                </label>
              ))}
            </div>
            <div className="actions">
              <button className="btn primary" disabled={!draftValid || saving} onClick={() => save(draftNums)}>
                <IconCheck /> Usa queste zone
              </button>
              {p?.proposal && (
                <button className="btn" onClick={() => setDraft(p.proposal!.floors.map(String))}>Riempi con la proposta</button>
              )}
              {state.source !== "garmin" && (
                <button className="btn" disabled={saving} onClick={() => save(null)}>Torna alle zone Garmin</button>
              )}
            </div>
            {!draftValid && <p className="warn-text small">Servono 5 valori interi crescenti tra 60 e 220.</p>}
            {message && <p className="ok-text small">{message}</p>}
            <p className="muted small">
              Cambiare le zone qui ricalcola il tempo in zona e gli insight dell'app. Per averle anche sull'orologio,
              impostale in Garmin Connect (Impostazioni utente → Zone di frequenza cardiaca → Corsa, in base alla FC di soglia).
            </p>
          </div>

          <div className="panel">
            <h2>Come misurare bene la soglia</h2>
            <ol className="howto">
              <li><strong>Test guidato Garmin</strong>: con la fascia, avvia dal Forerunner 265 il test guidato della soglia del lattato (Lactate Threshold) e segui le istruzioni. Tieni attivo il rilevamento automatico della soglia.</li>
              <li><strong>Oppure 30' a tutta, da solo</strong>: dopo 15' di riscaldamento corri 30' al massimo sostenibile. La media della FC degli <em>ultimi 20'</em> è la tua LTHR.</li>
              <li><strong>Imposta le zone in % della soglia</strong> (su Garmin e qui), non in % della FC massima.</li>
              <li><strong>Ripeti ogni 6-8 settimane</strong>: con l'allenamento la soglia sale.</li>
            </ol>
            <p className="muted small">Le corse facili dovrebbero restare sotto circa l'89% della LTHR (fine di Z2).</p>
          </div>
        </>
      )}
    </section>
  );
}
