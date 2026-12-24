import { useEffect, useMemo, useState } from "react";
import { api, type ActivityItem } from "../api";
import { SportIcon } from "../components/Icons";
import { ZoneBar } from "../components/ZoneBar";
import { duration, num, time } from "../format";

const GROUPS = [
  { id: "", label: "Tutte" },
  { id: "running", label: "Corsa" },
  { id: "tennis", label: "Tennis" },
  { id: "strength", label: "Forza" },
];

function mondayOf(iso: string): Date {
  const d = new Date(iso);
  d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  return d;
}

function weekLabel(monday: Date): string {
  const sunday = new Date(monday);
  sunday.setDate(monday.getDate() + 6);
  const f = (d: Date, m: boolean) => d.toLocaleDateString("it-IT", m ? { day: "numeric", month: "short" } : { day: "numeric" });
  const sameMonth = monday.getMonth() === sunday.getMonth();
  return `${f(monday, !sameMonth)} – ${f(sunday, true)}`;
}

export function Activities({ onOpen }: { onOpen: (id: number) => void }) {
  const [group, setGroup] = useState("");
  const [items, setItems] = useState<ActivityItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setItems(null);
    api.activities(group || undefined).then((r) => setItems(r.items)).catch((e) => setError(String(e)));
  }, [group]);

  const weeks = useMemo(() => {
    const map = new Map<number, ActivityItem[]>();
    for (const a of items ?? []) {
      const k = mondayOf(a.date).getTime();
      map.set(k, [...(map.get(k) ?? []), a]);
    }
    return [...map.entries()].map(([k, acts]) => {
      const runs = acts.filter((a) => a.sport_group === "running");
      return {
        monday: new Date(k),
        acts,
        km: runs.reduce((s, a) => s + (a.distance_km ?? 0), 0),
        runs: runs.length,
        time: acts.reduce((s, a) => s + (a.duration_s ?? 0), 0),
        load: acts.reduce((s, a) => s + (a.training_load ?? 0), 0),
      };
    });
  }, [items]);

  return (
    <section>
      <header className="page-head">
        <div>
          <h1>Attività</h1>
          <p className="muted">{items ? `${items.length} attività` : " "}</p>
        </div>
        <div className="chips">
          {GROUPS.map((g) => (
            <button key={g.id} className={g.id === group ? "chip on" : "chip"} onClick={() => setGroup(g.id)}>{g.label}</button>
          ))}
        </div>
      </header>
      {error && <p className="error">Errore nel caricamento: {error}</p>}
      {!items && !error && <div className="skeleton" />}
      {items && items.length === 0 && <p className="muted">Nessuna attività. Lancia una sincronizzazione.</p>}

      {weeks.map((w) => (
        <div key={w.monday.getTime()} className="week">
          <div className="week-head">
            <span className="week-title">{weekLabel(w.monday)}</span>
            <span className="week-stats">
              {w.runs > 0 && <span><strong>{num(w.km, 1)}</strong> km</span>}
              {w.runs > 0 && <span><strong>{w.runs}</strong> {w.runs === 1 ? "corsa" : "corse"}</span>}
              <span><strong>{duration(w.time)}</strong></span>
              {w.load > 0 && <span>carico <strong>{Math.round(w.load)}</strong></span>}
            </span>
          </div>
          <div className="list">
            {w.acts.map((a) => (
              <button key={a.id} className="act" onClick={() => onOpen(a.id)}>
                <span className={`act-icon ${a.sport_group}`}><SportIcon group={a.sport_group} /></span>
                <div className="act-main">
                  <div className="act-top">
                    <span className="act-title">{a.workout ?? a.name ?? a.sport}</span>
                    {a.te_label && <span className="tag">{a.te_label}</span>}
                  </div>
                  <div className="act-sub muted small">
                    {new Date(a.date).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "short" })} · {time(a.date)} · {a.sport}
                  </div>
                  <ZoneBar seconds={a.zone_seconds} />
                </div>
                <div className="act-metrics">
                  {a.distance_km != null && <div><strong>{num(a.distance_km, 2)}</strong><span>km</span></div>}
                  <div><strong>{duration(a.duration_s)}</strong><span>tempo</span></div>
                  {a.pace && <div><strong>{a.pace.replace("/km", "")}</strong><span>/km</span></div>}
                  {a.avg_hr != null && <div><strong>{a.avg_hr}</strong><span>bpm</span></div>}
                </div>
                <div className="act-badges">
                  {a.compliance != null && (
                    <span className={`badge ${a.compliance >= 80 ? "good" : a.compliance >= 50 ? "mid" : "warn"}`}>piano {Math.round(a.compliance)}%</span>
                  )}
                  {a.decoupling_pct != null && (
                    <span className={`badge ${a.decoupling_pct < 5 ? "good" : "warn"}`}>deriva {num(a.decoupling_pct, 1)}%</span>
                  )}
                </div>
              </button>
            ))}
          </div>
        </div>
      ))}
    </section>
  );
}
