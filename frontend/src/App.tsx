import { useEffect, useState } from "react";
import { api } from "./api";
import { Activities } from "./pages/Activities";
import { ActivityDetail } from "./pages/ActivityDetail";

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

type Route = { section: string; id?: number };

function parseHash(): Route {
  const [section, id] = window.location.hash.replace(/^#\/?/, "").split("/");
  return { section: section || "attivita", id: id ? Number(id) : undefined };
}

export default function App() {
  const [route, setRoute] = useState<Route>(parseHash);
  const [status, setStatus] = useState<string>("");

  useEffect(() => {
    const onHash = () => setRoute(parseHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    api
      .status()
      .then((s) =>
        setStatus(s.last_sync ? `Ultima sync ${new Date(s.last_sync).toLocaleString("it-IT")}` : "Mai sincronizzato"),
      )
      .catch(() => setStatus("Backend non raggiungibile"));
  }, []);

  const go = (hash: string) => (window.location.hash = hash);
  const section = SECTIONS.find((s) => s.id === route.section) ?? SECTIONS[1];

  let content;
  if (section.id === "attivita" && route.id) {
    content = <ActivityDetail id={route.id} onBack={() => go("#/attivita")} />;
  } else if (section.id === "attivita") {
    content = <Activities onOpen={(id) => go(`#/attivita/${id}`)} />;
  } else {
    content = (
      <>
        <h1>{section.label}</h1>
        <p className="muted">In arrivo nella fase {section.phase}.</p>
      </>
    );
  }

  return (
    <div className="layout">
      <nav className="nav">
        <div className="brand">Running Coach</div>
        {SECTIONS.map((s) => (
          <button key={s.id} className={s.id === section.id ? "active" : ""} onClick={() => go(`#/${s.id}`)}>
            {s.label}
          </button>
        ))}
        <div className="nav-foot muted small">{status}</div>
      </nav>
      <main className="content">{content}</main>
    </div>
  );
}
