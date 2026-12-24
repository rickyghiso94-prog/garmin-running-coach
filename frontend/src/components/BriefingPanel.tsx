import { useState } from "react";
import { api } from "../api";
import { CopyBox, copyText } from "./CopyBox";
import { IconChat } from "./Icons";

const CLAUDE_URL = "https://claude.ai/projects";

/** Prepara un briefing da incollare nel Claude Project personale. */
export function BriefingBox({ fetch, title, intro, button = "Prepara briefing" }: {
  fetch: () => Promise<{ markdown: string; demo: boolean }>; title: string; intro: string; button?: string;
}) {
  const [text, setText] = useState<string | null>(null);
  const [demo, setDemo] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = () => {
    setLoading(true);
    fetch()
      .then((r) => { setText(r.markdown); setDemo(r.demo); })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  };

  return (
    <div className="panel briefing">
      <div className="briefing-head">
        <span className="insight-icon coach"><IconChat /></span>
        <div>
          <h2>{title}</h2>
          <p className="muted small">{intro}</p>
        </div>
        {!text && (
          <button className="btn primary" onClick={load} disabled={loading}>
            {loading ? "Preparo…" : button}
          </button>
        )}
      </div>
      {error && <p className="error">Errore: {error}</p>}
      {demo && text && <p className="warn-text small">Briefing di DATI SINTETICI: serve solo a provare il flusso.</p>}
      {text && (
        <CopyBox text={text} label="Copia briefing" extra={
          <button className="btn" onClick={async () => {
            await copyText(text);
            window.open(CLAUDE_URL, "_blank", "noopener,noreferrer");
          }}>Copia e apri Claude</button>
        } />
      )}
      {text && <p className="muted small">"Copia e apri Claude" apre i tuoi Project: entra in "Running Coach", apri una nuova chat e incolla (Ctrl+V).</p>}
    </div>
  );
}

/** Briefing della singola corsa. */
export function BriefingPanel({ id }: { id: number }) {
  return (
    <BriefingBox fetch={() => api.briefing(id)} title="Analisi con il coach Claude"
      intro={'L\'app prepara un riepilogo minimizzato (niente GPS, luoghi o identificativi). Copialo e incollalo nel tuo Claude Project personale "Running Coach": le istruzioni sono nella sezione Coach.'} />
  );
}

/** Briefing della settimana: corse, carico e recupero degli ultimi 7 giorni. */
export function WeeklyBriefingPanel() {
  return (
    <BriefingBox fetch={api.weeklyBriefing} title="Revisione settimanale con il coach" button="Prepara briefing settimanale"
      intro="Riepilogo degli ultimi 7 giorni (corse, carico, HRV, FC a riposo, sonno) confrontato con le settimane precedenti, da incollare nel Claude Project per impostare la settimana successiva." />
  );
}
