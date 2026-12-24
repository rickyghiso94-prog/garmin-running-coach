// Stile comune dei grafici (tema scuro dell'app).
export const AXIS = {
  axisLine: { lineStyle: { color: "#3a4150" } },
  axisLabel: { color: "#8b93a3" },
  splitLine: { lineStyle: { color: "#222834" } },
};

export const LEGEND = { top: 0, textStyle: { color: "#aeb5c2" }, icon: "roundRect", itemWidth: 12, itemHeight: 4 };

export const COLORS = {
  accent: "#ff6b35", blue: "#60a5fa", green: "#34d399", yellow: "#fbbf24", red: "#f43f5e", violet: "#a78bfa",
  grey: "#8b93a3", z1: "#38bdf8", z3: "#eab308", z5: "#ef4444",
};

export function dayLabel(iso: string): string {
  return new Date(iso).toLocaleDateString("it-IT", { day: "numeric", month: "short" });
}
