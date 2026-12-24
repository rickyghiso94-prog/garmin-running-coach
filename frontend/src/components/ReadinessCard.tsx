import type { Readiness, Signal } from "../api";
import { IconAlert, IconCheck, IconInfo } from "./Icons";

const COLOR_LABEL = { green: "Via libera", yellow: "Con prudenza", red: "Priorità al recupero", grey: "Dati insufficienti" };
const SIGNAL_NAMES: Record<string, string> = { hrv: "HRV", rhr: "FC a riposo", sleep: "Sonno", load: "Carico" };

function SignalRow({ name, s }: { name: string; s: Signal }) {
  return (
    <div className={`signal ${s.level}`}>
      <span className="signal-icon">{s.level === "ok" ? <IconCheck /> : s.level === "na" ? <IconInfo /> : <IconAlert />}</span>
      <div>
        <strong>{name}</strong>
        <p>{s.text}</p>
      </div>
    </div>
  );
}

export function ReadinessCard({ r }: { r: Readiness }) {
  const day = new Date(r.day).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" });
  return (
    <div className={`readiness ${r.color}`}>
      <div className="readiness-head">
        <span className="readiness-dot" />
        <div>
          <span className="kpi-label">Stato di oggi{r.stale ? ` (ultimi dati: ${day})` : ""}</span>
          <h2>{COLOR_LABEL[r.color]}</h2>
          <p>{r.summary}</p>
        </div>
      </div>
      <div className="signals">
        {Object.entries(r.signals).map(([k, s]) => <SignalRow key={k} name={SIGNAL_NAMES[k] ?? k} s={s} />)}
      </div>
      <p className="muted small">
        {r.garmin.hrv_status && <>Stato HRV Garmin: {r.garmin.hrv_status.toLowerCase()} · </>}
        {r.garmin.sleep_score != null && <>punteggio sonno {r.garmin.sleep_score} · </>}
        {r.garmin.body_battery_max != null && <>Body Battery max {r.garmin.body_battery_max} · </>}
        {r.disclaimer}
      </p>
    </div>
  );
}
