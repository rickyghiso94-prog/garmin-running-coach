import { useEffect, useState } from "react";

// Sezioni del brief. `phase` indica in quale fase della roadmap diventano disponibili.
const SECTIONS = [
  { id: "dashboard", label: "Dashboard", phase: 2 },
  { id: "attivita", label: "Attività", phase: 1 },
  { id: "performance", label: "Performance", phase: 2 },
  { id: "recupero", label: "Recupero", phase: 2 },
  { id: "coach", label: "Coach", phase: 1 },
  { id: "override", label: "Training Override", phase: 3 },
  { id: "previsioni", label: "Race Predictor", phase: 3 },
  { id: "impostazioni", label: "Impostazioni", phase: 1 },
] as const;

type SectionId = (typeof SECTIONS)[number]["id"];

export default function App() {
  const [active, setActive] = useState<SectionId>("attivita");
  const [backend, setBackend] = useState<"..." | "ok" | "non raggiungibile">("...");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? setBackend("ok") : setBackend("non raggiungibile")))
      .catch(() => setBackend("non raggiungibile"));
  }, []);

  const section = SECTIONS.find((s) => s.id === active)!;

  return (
    <div className="layout">
      <nav className="nav">
        <div className="brand">Running Coach</div>
        {SECTIONS.map((s) => (
          <button key={s.id} className={s.id === active ? "active" : ""} onClick={() => setActive(s.id)}>
            {s.label}
          </button>
        ))}
      </nav>
      <main className="content">
        <h1>{section.label}</h1>
        <p className="muted">In arrivo nella fase {section.phase}.</p>
        <p className="muted small">Backend: {backend}</p>
      </main>
    </div>
  );
}
