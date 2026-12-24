import { useEffect, useState } from "react";
import { api, type ActivityItem } from "../api";
import { dateShort, duration, num, time } from "../format";

const GROUPS = [
  { id: "", label: "Tutte" },
  { id: "running", label: "Corsa" },
  { id: "tennis", label: "Tennis" },
  { id: "strength", label: "Forza" },
];

export function Activities({ onOpen }: { onOpen: (id: number) => void }) {
  const [group, setGroup] = useState("running");
  const [items, setItems] = useState<ActivityItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setItems(null);
    api
      .activities(group || undefined)
      .then((r) => setItems(r.items))
      .catch((e) => setError(String(e)));
  }, [group]);

  return (
    <section>
      <header className="page-head">
        <h1>Attività</h1>
        <div className="chips">
          {GROUPS.map((g) => (
            <button key={g.id} className={g.id === group ? "chip on" : "chip"} onClick={() => setGroup(g.id)}>
              {g.label}
            </button>
          ))}
        </div>
      </header>
      {error && <p className="error">Errore nel caricamento: {error}</p>}
      {!items && !error && <p className="muted">Caricamento…</p>}
      {items && items.length === 0 && <p className="muted">Nessuna attività. Lancia una sincronizzazione.</p>}
      <div className="list">
        {items?.map((a) => (
          <button key={a.id} className="row-card" onClick={() => onOpen(a.id)}>
            <div className="row-date">
              <strong>{dateShort(a.date)}</strong>
              <span className="muted small">{time(a.date)}</span>
            </div>
            <div className="row-main">
              <div className="row-title">
                {a.workout ?? a.name ?? a.sport}
                {a.te_label && <span className="tag">{a.te_label}</span>}
              </div>
              <div className="row-metrics">
                {a.distance_km != null && <span>{num(a.distance_km, 2, "km")}</span>}
                <span>{duration(a.duration_s)}</span>
                {a.pace && <span>{a.pace}</span>}
                {a.avg_hr != null && <span>{a.avg_hr} bpm</span>}
                {a.training_load != null && <span className="muted">carico {a.training_load}</span>}
              </div>
            </div>
            <div className="row-badges">
              {a.compliance != null && (
                <span className={`badge ${a.compliance >= 80 ? "good" : a.compliance >= 50 ? "mid" : "warn"}`}>
                  piano {Math.round(a.compliance)}%
                </span>
              )}
              {a.decoupling_pct != null && (
                <span className={`badge ${a.decoupling_pct < 5 ? "good" : "warn"}`}>
                  dec. {num(a.decoupling_pct, 1)}%
                </span>
              )}
            </div>
          </button>
        ))}
      </div>
    </section>
  );
}
