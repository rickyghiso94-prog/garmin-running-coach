import { useState } from "react";
import { api } from "../api";
import { CopyBox, copyText } from "./CopyBox";
import { IconChat } from "./Icons";

const CLAUDE_URL = "https://claude.ai/projects";

/** Prepara il briefing della corsa da incollare nel Claude Project personale. */
export function BriefingPanel({ id }: { id: number }) {
  const [text, setText] = useState<string | null>(null);
  const [demo, setDemo] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = () => {
    setLoading(true);
    api.briefing(id)
      .then((r) => { setText(r.markdown); setDemo(r.demo); })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  };

  return (
    <div className="panel briefing">
      <div className="briefing-head">
        <span className="insight-icon coach"><IconChat /></span>
        <div>
          <h2>Analisi con il coach Claude</h2>
          <p className="muted small">
            L'app prepara un riepilogo minimizzato (niente GPS, luoghi o identificativi). Copialo e incollalo nel tuo
            Claude Project personale "Running Coach": le istruzioni sono nella sezione Coach.
          </p>
        </div>
        {!text && (
          <button className="btn primary" onClick={load} disabled={loading}>
            {loading ? "Preparo…" : "Prepara briefing"}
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
