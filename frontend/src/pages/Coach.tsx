import { useEffect, useState } from "react";
import { api } from "../api";
import { CopyBox } from "../components/CopyBox";

const STEPS = [
  { t: "Crea il Project", d: "Su claude.ai con il tuo account personale: Projects → Create project → nome \"Running Coach\"." },
  { t: "Incolla le istruzioni", d: "Nel Project apri \"Instructions\" e incolla il testo qui sotto. Va fatto una volta sola." },
  { t: "Dopo ogni corsa", d: "Apri la corsa nell'app → \"Prepara briefing\" → Copia, poi incollalo in una nuova chat del Project." },
  { t: "Fai domande", d: "Il coach risponde sulla base dei dati e delle regole del Project. Puoi aggiungere sensazioni e contesto." },
];

export function Coach() {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.coachInstructions().then((r) => setText(r.markdown)).catch((e) => setError(String(e)));
  }, []);

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Coach</h1>
          <p className="muted">L'analisi con l'AI avviene nel tuo Claude Project personale: costo zero, l'app non invia dati a nessuno.</p>
        </div>
      </header>

      <div className="steps">
        {STEPS.map((s, i) => (
          <div key={s.t} className="step">
            <span className="step-n">{i + 1}</span>
            <div>
              <h3>{s.t}</h3>
              <p className="muted small">{s.d}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="panel">
        <h2>Istruzioni del Project</h2>
        <p className="muted small">
          Usa un account Claude personale, non quello aziendale: i briefing contengono dati sulla salute.
        </p>
        {error && <p className="error">Errore: {error}</p>}
        {text && <CopyBox text={text} label="Copia istruzioni" maxHeight={520} />}
      </div>
    </section>
  );
}
