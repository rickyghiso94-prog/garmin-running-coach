// Tipi e chiamate verso il backend FastAPI.

export interface ActivityItem {
  id: number;
  date: string;
  sport: string;
  sport_group: string;
  name: string | null;
  distance_km: number | null;
  duration_s: number | null;
  pace: string | null;
  avg_hr: number | null;
  training_load: number | null;
  te_label: string | null;
  workout: string | null;
  compliance: number | null;
  decoupling_pct: number | null;
  zone_seconds: Record<string, number> | null;
  elevation_gain_m: number | null;
}

export interface GoalRace {
  name: string;
  date: string;
  distance_km: number;
  target_time_s: number;
}

export interface Status {
  demo: boolean;
  goal_race: GoalRace | null;
  activities: number;
  last_sync: string | null;
  last_error: string | null;
}

export interface Insight {
  level: "positive" | "attention" | "info";
  title: string;
  text: string;
  reliability: string;
  topic: string;
}

export interface PlannedRow {
  step_index: number;
  lap_number: number;
  segment: string;
  target: string;
  target_type: string;
  target_low: number | null;
  target_high: number | null;
  actual_speed_ms: number | null;
  actual_pace: string | null;
  actual_hr: number | null;
  status: string;
  deviation_pct: number | null;
  duration_completion: number | null;
}

export interface StreamData {
  t_min: (number | null)[];
  distance_km: (number | null)[];
  speed_ms: (number | null)[];
  gap_speed_ms: (number | null)[];
  heart_rate: (number | null)[];
  altitude_m: (number | null)[] | null;
  power_w?: (number | null)[];
  cadence_spm?: (number | null)[];
  gct_ms?: (number | null)[];
  vertical_oscillation_mm?: (number | null)[];
  vertical_ratio_pct?: (number | null)[];
  step_length_mm?: (number | null)[];
}

export interface ActivityDetail extends ActivityItem {
  summary: Record<string, number | string | null>;
  feedback: { rpe: number | null; feel: string | null; compliance: number | null };
  derived: {
    decoupling_pct: number | null;
    decoupling_reliability: string | null;
    efficiency_factor: number | null;
    ef_reliability: string | null;
    notes: Record<string, string[]> | null;
  };
  zones: { floors: number[] | null; seconds: Record<string, number> | null };
  planned: { name: string | null; phrase: string | null; rows: PlannedRow[]; missing_steps: number[] } | null;
  laps: {
    n: number;
    duration_s: number | null;
    distance_m: number | null;
    pace: string | null;
    avg_hr: number | null;
    avg_power_w: number | null;
    avg_cadence_spm: number | null;
  }[];
  insights: Insight[];
  stream: StreamData | null;
}

export interface SyncState {
  running: boolean;
  started_at: string | null;
  finished_at: string | null;
  result: { seen: number; new: number; fit: number; errors: number } | null;
  error: string | null;
}

export interface HrZonesState {
  garmin: number[] | null;
  custom: { floors: number[]; set_at: string } | null;
  effective: number[] | null;
  source: "garmin" | "personalizzate";
  recomputed?: number;
  profile?: {
    runs_analysed: number;
    days: number;
    max_hr: { bpm: number; date: string; confirmed_by: number } | null;
    lthr: { bpm: number; date: string; reliability: string; from_hard_session: boolean; hard_sessions: number } | null;
    proposal: { floors: number[]; method: string } | null;
    garmin_pct_of_lthr?: number[] | null;
    easy_check: { easy_runs: number; over_with_current: number | null; over_with_proposal: number } | null;
  };
}

async function put<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

export const api = {
  status: () => get<Status>("/api/status"),
  activities: (group?: string, limit = 200) =>
    get<{ total: number; items: ActivityItem[] }>(
      `/api/activities?limit=${limit}${group ? `&group=${encodeURIComponent(group)}` : ""}`,
    ),
  activity: (id: number) => get<ActivityDetail>(`/api/activities/${id}`),
  briefing: (id: number) => get<{ markdown: string; demo: boolean }>(`/api/activities/${id}/briefing`),
  coachInstructions: () => get<{ markdown: string }>("/api/coach/instructions"),
  syncState: () => get<SyncState>("/api/sync"),
  startSync: async () => {
    const r = await fetch("/api/sync", { method: "POST" });
    if (!r.ok && r.status !== 409) throw new Error(`${r.status} ${r.statusText}`);
  },
  hrZones: () => get<HrZonesState>("/api/settings/hr-zones"),
  setHrZones: (floors: number[] | null) => put<HrZonesState>("/api/settings/hr-zones", { floors }),
};
