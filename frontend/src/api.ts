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

export type Level = "ok" | "watch" | "attention" | "na";

export interface Signal { level: Level; text: string; [k: string]: unknown }

export interface Readiness {
  day: string;
  stale: boolean;
  color: "green" | "yellow" | "red" | "grey";
  summary: string;
  signals: { hrv: Signal; rhr: Signal; sleep: Signal; load: Signal & { atl?: number; ctl?: number; tsb?: number; acwr?: number | null } };
  garmin: { hrv_status: string | null; body_battery_max: number | null; sleep_score: number | null };
  disclaimer: string;
}

export interface RecoveryDay {
  day: string; resting_hr: number | null; hrv: number | null; hrv_avg7: number | null; hrv_low: number | null;
  hrv_high: number | null; hrv_status: string | null; sleep_h: number | null; sleep_need_h: number | null;
  sleep_score: number | null; body_battery_max: number | null; stress: number | null;
}

export interface LoadPoint { day: string; load: number; atl: number; ctl: number; tsb: number; acwr: number | null; reliable: boolean }

export interface WeekStats {
  week: string; km: number; runs: number; time_s: number; load: number; other: number; longest_km: number;
  z_low_pct: number | null; z_mid_pct: number | null; z_high_pct: number | null;
  ef_easy: number | null; cadence_easy: number | null; gct_easy: number | null;
}

export interface BandPoint {
  week: string; minutes?: number; runs?: number; cadence_spm?: number | null; gct_ms?: number | null; vr_pct?: number | null;
  reliability?: "bassa" | "media";
}

export interface PaceBand { key: string; label: string; minutes: number; points: BandPoint[] }

export interface Performance {
  load: LoadPoint[]; weeks: WeekStats[]; last7: WeekStats; prev7: WeekStats; vo2max: { day: string; vo2max: number }[]; history_days: number; notes: string[];
  dynamics_by_pace: { race_pace_s_km: number | null; bands: PaceBand[] };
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

/** Con l'app online serve il login: una risposta 401 fa comparire la schermata di accesso. */
export const AUTH_EVENT = "rc-auth-required";

async function errorText(r: Response): Promise<string> {
  const detail = (await r.json().catch(() => null))?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return "Valori non validi: controlla i campi.";
  return `${r.status} ${r.statusText}`;
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method, credentials: "same-origin",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (r.status === 401) window.dispatchEvent(new Event(AUTH_EVENT));
  if (!r.ok) throw new Error(await errorText(r));
  return r.json() as Promise<T>;
}

const put = <T,>(path: string, body: unknown) => send<T>("PUT", path, body);
const post = <T,>(path: string, body?: unknown) => send<T>("POST", path, body);
const patch = <T,>(path: string, body: unknown) => send<T>("PATCH", path, body);
const get = <T,>(path: string) => send<T>("GET", path);

// ---------- Tecnica di corsa ----------
export interface TechMetric {
  key: string; name: string; unit: string; digits: number; value: number; band: { index: number; label: string } | null;
  baseline: number | null; vs_baseline_pct: number | null; fatigue_pct: number | null;
  better: "higher" | "lower" | "balanced" | null; what: string; why: string;
}
export interface TechFinding { metric: string; level: "ok" | "watch" | "attention" | "info"; text: string }
export interface Technique {
  metrics: TechMetric[]; findings: TechFinding[]; reference: { pace: string; runs: number } | null;
  drift: { speed_change_pct: number; comparable: boolean; hr_change: number | null } | null;
}

// ---------- Fase 3 ----------
export interface PredMethod { id: string; name: string; time_s: number; note: string; detail: Record<string, number> }
export interface RacePrediction {
  methods: PredMethod[]; range_s: [number, number] | null; central_s: number | null; agreement: string | null;
  vs_target: { delta_s: number; verdict: "sotto" | "in_range" | "sopra" } | null;
  goal: GoalRace | null; warnings: string[]; disclaimer: string;
  trend: ({ day: string; central_s: number | null } & Record<string, number | string | null>)[];
  inputs: { weekly_km: number | null; mean_pace_s_km: number | null; longest_6w_km: number;
    efforts: { distance_m: number; time_s: number }[] };
}
export interface Diary {
  day?: string; energy: number | null; soreness: number | null; pain_level: number | null; pain_area: string | null;
  illness: boolean | null; motivation: number | null; sleep_quality: number | null; notes: string | null;
}
export type SessionType = "facile" | "recupero" | "lungo" | "medio" | "soglia" | "ripetute" | "gara" | "riposo";
export interface Planned {
  type: SessionType; duration_min?: number | null; reps?: number | null; rep_desc?: string | null;
  rec_desc?: string | null; description?: string | null;
}
export interface GarminReco { readiness?: number | null; advice?: "ok" | "moderate" | "recover" | null }
export interface Evaluation {
  decision: "as_planned" | "reduce" | "easy" | "rest"; label: string; summary: string; reasons: string[];
  alternative: { step: string; duration: string; target: string }[] | null; alternative_note: string | null;
  red_flag: boolean; disclaimer: string;
}
export interface OverrideItem {
  id: number; day: string; planned: Planned; garmin: GarminReco | null; decision: Evaluation["decision"]; label: string;
  reasons: string[]; alternative_note: string | null; choice: "planned" | "alternative" | "rest" | null;
  outcome_notes: string | null; runs: { id: number; km: number; duration_s: number | null; training_load: number | null }[];
}
export type Choice = OverrideItem["choice"];

export const api = {
  status: () => get<Status>("/api/status"),
  activities: (group?: string, limit = 200) =>
    get<{ total: number; items: ActivityItem[] }>(
      `/api/activities?limit=${limit}${group ? `&group=${encodeURIComponent(group)}` : ""}`,
    ),
  activity: (id: number) => get<ActivityDetail>(`/api/activities/${id}`),
  briefing: (id: number) => get<{ markdown: string; demo: boolean }>(`/api/activities/${id}/briefing`),
  technique: (id: number) => get<{ technique: Technique | null }>(`/api/activities/${id}/technique`),
  weeklyBriefing: () => get<{ markdown: string; demo: boolean }>("/api/briefing/weekly"),
  coachInstructions: () => get<{ markdown: string }>("/api/coach/instructions"),
  syncState: () => get<SyncState>("/api/sync"),
  startSync: async () => {
    const r = await fetch("/api/sync", { method: "POST", credentials: "same-origin" });
    if (r.status === 401) window.dispatchEvent(new Event(AUTH_EVENT));
    if (!r.ok && r.status !== 409) throw new Error(`${r.status} ${r.statusText}`);
  },
  recovery: (days = 90) => get<{ readiness: Readiness; series: RecoveryDay[] }>(`/api/recovery?days=${days}`),
  performance: (days = 180) => get<Performance>(`/api/performance?days=${days}`),
  hrZones: () => get<HrZonesState>("/api/settings/hr-zones"),
  setHrZones: (floors: number[] | null) => put<HrZonesState>("/api/settings/hr-zones", { floors }),
  racePredictor: () => get<RacePrediction>("/api/race-predictor"),
  diary: (days = 30) => get<{ items: Diary[] }>(`/api/diary?days=${days}`),
  saveDiary: (day: string, d: Diary) => put<Diary>(`/api/diary/${day}`, d),
  evaluateOverride: (planned: Planned, garmin: GarminReco | null) =>
    post<{ day: string; evaluation: Evaluation; readiness: Readiness; diary: Diary | null; briefing: string; demo: boolean }>(
      "/api/override/evaluate", { planned, garmin }),
  saveOverride: (planned: Planned, garmin: GarminReco | null, choice: Choice) =>
    post<OverrideItem>("/api/override", { planned, garmin, choice }),
  overrides: (days = 60) => get<{ items: OverrideItem[] }>(`/api/override?days=${days}`),
  patchOverride: (id: number, body: { choice?: Choice; outcome_notes?: string | null }) =>
    patch<OverrideItem>(`/api/override/${id}`, body),
  login: (password: string) => post<{ ok: boolean }>("/api/auth/login", { password }),
  logout: () => post<{ ok: boolean }>("/api/auth/logout"),
  authState: () => get<{ required: boolean; authenticated: boolean }>("/api/auth/state"),
};
