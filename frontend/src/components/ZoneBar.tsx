export const ZONE_COLORS: Record<string, string> = {
  Z0: "#475569", Z1: "#38bdf8", Z2: "#22c55e", Z3: "#eab308", Z4: "#f97316", Z5: "#ef4444",
};

/** Barra impilata con la distribuzione del tempo nelle zone FC. */
export function ZoneBar({ seconds, height = 6 }: { seconds: Record<string, number> | null; height?: number }) {
  if (!seconds) return null;
  const zones = ["Z0", "Z1", "Z2", "Z3", "Z4", "Z5"];
  const total = zones.reduce((s, z) => s + (seconds[z] ?? 0), 0);
  if (total <= 0) return null;
  const title = zones.map((z) => `${z} ${Math.round(((seconds[z] ?? 0) / total) * 100)}%`).join(" · ");
  return (
    <div className="zonebar" style={{ height }} title={title}>
      {zones.map((z) => {
        const w = ((seconds[z] ?? 0) / total) * 100;
        return w > 0 ? <span key={z} style={{ width: `${w}%`, background: ZONE_COLORS[z] }} /> : null;
      })}
    </div>
  );
}
