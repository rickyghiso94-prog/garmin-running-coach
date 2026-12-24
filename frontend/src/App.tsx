import { useEffect, useState, type ReactNode } from "react";
import { AUTH_EVENT, api, type Status, type SyncState } from "./api";
import {
  IconChart, IconChat, IconDashboard, IconRefresh, IconFlag, IconGear, IconHeart, IconList, IconRun, IconSwap,
} from "./components/Icons";
import { Activities } from "./pages/Activities";
import { ActivityDetail } from "./pages/ActivityDetail";
import { Coach } from "./pages/Coach";
import { Dashboard } from "./pages/Dashboard";
import { Override } from "./pages/Override";
import { PerformancePage } from "./pages/PerformancePage";
import { RacePredictor } from "./pages/RacePredictor";
import { Recovery } from "./pages/Recovery";
import { Settings } from "./pages/Settings";
import { duration } from "./format";
import { Login } from "./pages/Login";

// Sezioni del brief. `phase` indica in quale fase della roadmap diventano disponibili.
const SECTIONS: { id: string; label: string; short: string; phase: number; icon: ReactNode }[] = [
  { id: "dashboard", label: "Dashboard", short: "Home", phase: 2, icon: <IconDashboard /> },
  { id: "attivita", label: "Attività", short: "Attività", phase: 1, icon: <IconList /> },
  { id: "performance", label: "Performance", short: "Performance", phase: 2, icon: <IconChart /> },
  { id: "recupero", label: "Recupero", short: "Recupero", phase: 2, icon: <IconHeart /> },
  { id: "coach", label: "Coach", short: "Coach", phase: 1, icon: <IconChat /> },
  { id: "override", label: "Training Override", short: "Oggi", phase: 3, icon: <IconSwap /> },
  { id: "previsioni", label: "Race Predictor", short: "Previsione", phase: 3, icon: <IconFlag /> },
  { id: "impostazioni", label: "Impostazioni", short: "Impostazioni", phase: 1, icon: <IconGear /> },
];
const AVAILABLE = new Set(SECTIONS.map((s) => s.id));
// Barra in basso sul telefono: le 4 sezioni d'uso quotidiano più "Altro".
const TABS = ["dashboard", "override", "attivita", "recupero"];

type Route = { section: string; id?: number };

function parseHash(): Route {
  const [section, id] = window.location.hash.replace(/^#\/?/, "").split("/");
  return { section: section || "dashboard", id: id ? Number(id) : undefined };
}

function GoalCard({ status }: { status: Status | null }) {
  const g = status?.goal_race;
  if (!g) return null;
  const days = Math.ceil((new Date(g.date).getTime() - Date.now()) / 86_400_000);
  const pace = g.target_time_s / g.distance_km;
  return (
    <div className="goal">
      <div className="goal-label">Obiettivo</div>
      <div className="goal-name">{g.name}</div>
      <div className="goal-days"><strong>{days}</strong> giorni</div>
      <div className="goal-target">{duration(g.target_time_s)} · {Math.floor(pace / 60)}:{String(Math.floor(pace % 60)).padStart(2, "0")}/km</div>
    </div>
  );
}

export default function App() {
  const [route, setRoute] = useState<Route>(parseHash);
  const [status, setStatus] = useState<Status | null>(null);
  const [statusError, setStatusError] = useState(false);

  useEffect(() => {
    const onHash = () => {
      setRoute(parseHash());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const [refresh, setRefresh] = useState(0);
  const [sync, setSync] = useState<SyncState | null>(null);
  const [more, setMore] = useState(false);
  // null = non ancora verificato; true = serve il login (app online); false = accesso consentito.
  const [needLogin, setNeedLogin] = useState<boolean | null>(null);
  const [loginRequired, setLoginRequired] = useState(false);

  useEffect(() => {
    api.authState().then((a) => { setLoginRequired(a.required); setNeedLogin(a.required && !a.authenticated); })
      .catch(() => setNeedLogin(false));
    const onAuth = () => setNeedLogin(true);
    window.addEventListener(AUTH_EVENT, onAuth);
    return () => window.removeEventListener(AUTH_EVENT, onAuth);
  }, []);

  useEffect(() => {
    if (needLogin !== false) return;
    api.status().then((s) => { setStatus(s); setStatusError(false); }).catch(() => setStatusError(true));
  }, [refresh, needLogin]);

  useEffect(() => {
    if (needLogin !== false) return;
    api.syncState().then(setSync).catch(() => undefined);
  }, [needLogin]);

  useEffect(() => setMore(false), [route]);

  // Durante una sincronizzazione interroga lo stato ogni 1,5 s; alla fine ricarica i dati della pagina.
  useEffect(() => {
    if (!sync?.running) return;
    const timer = setInterval(() => {
      api.syncState().then((s) => {
        setSync(s);
        if (!s.running) setRefresh((n) => n + 1);
      }).catch(() => undefined);
    }, 1500);
    return () => clearInterval(timer);
  }, [sync?.running]);

  const startSync = () => {
    api.startSync().then(() => api.syncState()).then(setSync).catch(() => undefined);
  };

  const go = (hash: string) => (window.location.hash = hash);
  const section = SECTIONS.find((s) => s.id === route.section) ?? SECTIONS[0];

  let content;
  if (section.id === "dashboard") {
    content = <Dashboard onOpen={(id) => go(`#/attivita/${id}`)} />;
  } else if (section.id === "override") {
    content = <Override />;
  } else if (section.id === "previsioni") {
    content = <RacePredictor />;
  } else if (section.id === "recupero") {
    content = <Recovery />;
  } else if (section.id === "performance") {
    content = <PerformancePage />;
  } else if (section.id === "attivita" && route.id) {
    content = <ActivityDetail id={route.id} onBack={() => go("#/attivita")} />;
  } else if (section.id === "attivita") {
    content = <Activities onOpen={(id) => go(`#/attivita/${id}`)} />;
  } else if (section.id === "coach") {
    content = <Coach />;
  } else if (section.id === "impostazioni") {
    content = <Settings />;
  } else {
    content = (
      <div className="empty">
        <div className="empty-icon">{section.icon}</div>
        <h1>{section.label}</h1>
        <p className="muted">In arrivo nella fase {section.phase} della roadmap.</p>
      </div>
    );
  }

  if (needLogin === null) return <div className="boot" />;
  if (needLogin) return <Login onDone={() => { setNeedLogin(false); setRefresh((n) => n + 1); }} />;

  const lastSync = statusError ? "Backend non raggiungibile" : status?.last_sync
    ? `ultima: ${new Date(status.last_sync).toLocaleString("it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}`
    : "mai sincronizzato";
  const logout = () => api.logout().finally(() => setNeedLogin(true));

  return (
    <div className="layout">
      <header className="topbar">
        <span className="brand-mark"><IconRun size={16} /></span>
        <strong>{section.label}</strong>
        <button className={`icon-btn ${sync?.running ? "spinning" : ""}`} onClick={startSync} disabled={sync?.running}
          aria-label="Sincronizza ora" title={lastSync}>
          <IconRefresh />
        </button>
      </header>
      <nav className="tabbar" aria-label="Sezioni principali">
        {TABS.map((id) => SECTIONS.find((s) => s.id === id)!).map((s) => (
          <button key={s.id} className={s.id === section.id && !more ? "tab active" : "tab"} onClick={() => go(`#/${s.id}`)}>
            {s.icon}<span>{s.short}</span>
          </button>
        ))}
        <button className={more || !TABS.includes(section.id) ? "tab active" : "tab"} onClick={() => setMore((m) => !m)}>
          <IconList /><span>Altro</span>
        </button>
      </nav>
      {more && (
        <div className="sheet" onClick={() => setMore(false)}>
          <div className="sheet-body" onClick={(e) => e.stopPropagation()}>
            {SECTIONS.filter((s) => !TABS.includes(s.id)).map((s) => (
              <button key={s.id} className="nav-item" onClick={() => go(`#/${s.id}`)}>{s.icon}<span>{s.label}</span></button>
            ))}
            <div className="sheet-foot muted small">
              Sync {lastSync}
              {loginRequired && <button className="btn" onClick={logout}>Esci</button>}
            </div>
          </div>
        </div>
      )}
      <nav className="nav">
        <div className="brand">
          <span className="brand-mark"><IconRun size={18} /></span>
          <span>Running Coach</span>
        </div>
        {SECTIONS.map((s) => (
          <button key={s.id} className={`nav-item ${s.id === section.id ? "active" : ""} ${AVAILABLE.has(s.id) ? "" : "soon"}`}
            onClick={() => go(`#/${s.id}`)}>
            {s.icon}
            <span>{s.label}</span>
            {!AVAILABLE.has(s.id) && <em>F{s.phase}</em>}
          </button>
        ))}
        <div className="nav-foot">
          <GoalCard status={status} />
          <button className={`sync-btn ${sync?.running ? "spinning" : ""}`} onClick={startSync} disabled={sync?.running}>
            <IconRefresh />
            <span>
              <strong>{sync?.running ? "Sincronizzo…" : "Sincronizza ora"}</strong>
              <em>{lastSync}</em>
            </span>
          </button>
          {sync?.error && !sync.running && <div className="sync-msg error small">{sync.error}</div>}
          {sync?.result && !sync.running && (
            <div className="sync-msg muted small">
              {sync.result.new > 0 ? `${sync.result.new} nuove attività` : "Nessuna attività nuova"}
              {sync.result.errors > 0 ? ` · ${sync.result.errors} errori` : ""}
            </div>
          )}
          {loginRequired && <button className="link-btn small" onClick={logout}>Esci</button>}
        </div>
      </nav>
      <main className="content">
        {status?.demo && (
          <div className="demo-banner">DATI SINTETICI · modalità demo: nessuno di questi dati è reale</div>
        )}
        <div key={refresh}>{content}</div>
      </main>
    </div>
  );
}
