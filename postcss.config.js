/**
 * API client for the dashboard backend.
 *
 * Types mirror backend/app/models/schemas.py — keep them in sync.
 * The backend is the source of truth; if a shape changes, change Python first,
 * then TypeScript.
 */

export type ActivityCategory = "Call" | "Email" | "Meeting" | "Task";
export type DealType = "New" | "Expansion" | "Renewal";

export interface FilterParams {
  team?: string;
  rep_id?: string;
  days?: number;
  activity_type?: ActivityCategory;
  family?: string;
  deal_type?: DealType;
}

export interface KpiSummary {
  total_activities: number;
  activities_per_rep_per_week: number;
  pipeline_created: number;
  closed_won: number;
  forecast_accuracy_pct: number;
  account_coverage_pct: number;
  at_risk_accounts: number;
  rep_count: number;
  weeks_in_window: number;
}

export interface WeeklyVolumePoint {
  week_start: string;
  calls: number;
  emails: number;
  meetings: number;
  tasks: number;
}

export interface RepActivityMix {
  rep_id: string;
  rep_name: string;
  team: string;
  calls_pct: number;
  emails_pct: number;
  meetings_pct: number;
  tasks_pct: number;
  total_activities: number;
}

export interface FamilyMixPoint {
  rep_id: string;
  rep_name: string;
  shares: Record<string, number>;
}

export interface FunnelStage {
  stage: string;
  counts_by_motion: Record<DealType, number>;
}

export interface VelocityByMotion {
  deal_type: DealType;
  median_days_to_close: number;
  sample_size: number;
}

export interface CoachingFlag {
  rep_id: string;
  rep_name: string;
  team: string;
  severity: "high" | "medium" | "low";
  label: string;
  detail: string;
}

export interface AccountCoverageRow {
  account_id: string;
  account_name: string;
  owner_name: string;
  arr: number;
  days_since_touch: number;
  open_opps: number;
}

export interface LeaderboardRow {
  rep_id: string;
  rep_name: string;
  team: string;
  activities: number;
  pipeline: number;
  won: number;
  forecast_accuracy_pct: number;
  coverage_pct: number;
  at_risk_accounts: number;
}

export interface FilterOptions {
  teams: string[];
  families: string[];
  deal_types: DealType[];
  activity_types: ActivityCategory[];
}

function buildQuery(filters: FilterParams, extra: Record<string, string> = {}): string {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
  });
  Object.entries(extra).forEach(([k, v]) => params.set(k, v));
  const s = params.toString();
  return s ? `?${s}` : "";
}

async function get<T>(path: string): Promise<T> {
  // In dev: Vite proxies /api to the backend (see vite.config.ts)
  // In prod: VITE_API_URL is the full backend URL (e.g. https://api.example.com)
  const baseUrl = import.meta.env.VITE_API_URL ?? "";
  const res = await fetch(`${baseUrl}/api${path}`);
  if (!res.ok) throw new Error(`API error ${res.status} on ${path}`);
  return res.json();
}

export const api = {
  filterOptions: () => get<FilterOptions>("/filters/options"),
  kpis: (f: FilterParams) => get<KpiSummary>(`/kpis${buildQuery(f)}`),
  volume: (f: FilterParams) => get<WeeklyVolumePoint[]>(`/volume${buildQuery(f)}`),
  activityMix: (f: FilterParams) => get<RepActivityMix[]>(`/activity-mix${buildQuery(f)}`),
  familyMix: (f: FilterParams, mode: "activities" | "pipeline" | "won") =>
    get<FamilyMixPoint[]>(`/family-mix${buildQuery(f, { mode })}`),
  velocity: (f: FilterParams) => get<VelocityByMotion[]>(`/velocity${buildQuery(f)}`),
  funnel: (f: FilterParams) => get<FunnelStage[]>(`/funnel${buildQuery(f)}`),
  coaching: (f: FilterParams) => get<CoachingFlag[]>(`/coaching${buildQuery(f)}`),
  untouched: (f: FilterParams) => get<AccountCoverageRow[]>(`/coverage/untouched${buildQuery(f)}`),
  leaderboard: (f: FilterParams) => get<LeaderboardRow[]>(`/leaderboard${buildQuery(f)}`),
};
