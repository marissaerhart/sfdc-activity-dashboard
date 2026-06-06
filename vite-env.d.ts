import useSWR from "swr";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type FilterParams } from "../lib/api";

const TYPE_COLORS: Record<string, string> = {
  calls: "#378ADD",
  emails: "#1D9E75",
  meetings: "#D85A30",
  tasks: "#7F77DD",
};
const FAMILY_COLORS: Record<string, string> = {
  Platform: "#534AB7",
  Analytics: "#0F6E56",
  Security: "#993C1D",
  Services: "#888780",
};
const DEAL_COLORS: Record<string, string> = {
  New: "#185FA5",
  Expansion: "#639922",
  Renewal: "#BA7517",
};

function Card({ title, subtitle, children, action }: { title: string; subtitle?: string; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="bg-white border border-line rounded-md p-5 mb-4">
      <div className="flex justify-between items-start mb-1 flex-wrap gap-2">
        <div className="text-sm font-medium">{title}</div>
        {action}
      </div>
      {subtitle && <div className="text-xs text-muted mb-3">{subtitle}</div>}
      {children}
    </div>
  );
}

export function VolumeChart({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["volume", filters], () => api.volume(filters));
  return (
    <Card title="Activity volume over time" subtitle="Weekly logged activities by type">
      <div style={{ width: "100%", height: 240 }}>
        <ResponsiveContainer>
          <BarChart data={data || []}>
            <CartesianGrid stroke="#eee" vertical={false} />
            <XAxis dataKey="week_start" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="calls" stackId="a" fill={TYPE_COLORS.calls} />
            <Bar dataKey="emails" stackId="a" fill={TYPE_COLORS.emails} />
            <Bar dataKey="meetings" stackId="a" fill={TYPE_COLORS.meetings} />
            <Bar dataKey="tasks" stackId="a" fill={TYPE_COLORS.tasks} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export function ActivityMixChart({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["activity-mix", filters], () => api.activityMix(filters));
  const rows = (data || []).map((r) => ({
    name: r.rep_name,
    Calls: r.calls_pct,
    Emails: r.emails_pct,
    Meetings: r.meetings_pct,
    Tasks: r.tasks_pct,
  }));
  return (
    <Card title="Activity mix by rep" subtitle="Composition of logged activities (top 10)">
      <div style={{ width: "100%", height: 280 }}>
        <ResponsiveContainer>
          <BarChart data={rows} layout="vertical" stackOffset="expand">
            <CartesianGrid stroke="#eee" horizontal={false} />
            <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
            <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
            <Tooltip formatter={(v: number) => `${v}%`} />
            <Bar dataKey="Calls" stackId="a" fill={TYPE_COLORS.calls} />
            <Bar dataKey="Emails" stackId="a" fill={TYPE_COLORS.emails} />
            <Bar dataKey="Meetings" stackId="a" fill={TYPE_COLORS.meetings} />
            <Bar dataKey="Tasks" stackId="a" fill={TYPE_COLORS.tasks} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export function FamilyMixChart({ filters }: { filters: FilterParams }) {
  const [mode, setMode] = useState<"activities" | "pipeline" | "won">("activities");
  const { data } = useSWR(["family-mix", filters, mode], () => api.familyMix(filters, mode));
  const rows = (data || []).map((r) => ({
    name: r.rep_name,
    ...r.shares,
  }));
  const subtitleMap = {
    activities: "Share of activities on opps, by product family",
    pipeline: "Share of pipeline $ created, by product family",
    won: "Share of closed-won $, by product family",
  };
  return (
    <Card
      title="Product family mix by rep"
      subtitle={subtitleMap[mode]}
      action={
        <div className="flex gap-1">
          {(["activities", "pipeline", "won"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`text-xs px-2 py-1 rounded border ${
                mode === m ? "bg-bgsoft border-line" : "bg-white border-line text-muted hover:bg-bgsoft"
              }`}
            >
              {m === "activities" ? "Activities" : m === "pipeline" ? "Pipeline $" : "Closed-won $"}
            </button>
          ))}
        </div>
      }
    >
      <div style={{ width: "100%", height: 300 }}>
        <ResponsiveContainer>
          <BarChart data={rows} layout="vertical" stackOffset="expand">
            <CartesianGrid stroke="#eee" horizontal={false} />
            <XAxis type="number" tickFormatter={(v) => `${Math.round(v * 100)}%`} tick={{ fontSize: 11 }} />
            <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
            <Tooltip formatter={(v: number) => `${v}%`} />
            {Object.keys(FAMILY_COLORS).map((fam) => (
              <Bar key={fam} dataKey={fam} stackId="a" fill={FAMILY_COLORS[fam]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export function FunnelChart({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["funnel", filters], () => api.funnel(filters));
  const rows = (data || []).map((stage) => ({
    stage: stage.stage,
    ...stage.counts_by_motion,
  }));
  return (
    <Card title="Stage conversion funnel" subtitle="Where deals leak, by motion">
      <div style={{ width: "100%", height: 260 }}>
        <ResponsiveContainer>
          <BarChart data={rows}>
            <CartesianGrid stroke="#eee" vertical={false} />
            <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="New" fill={DEAL_COLORS.New} />
            <Bar dataKey="Expansion" fill={DEAL_COLORS.Expansion} />
            <Bar dataKey="Renewal" fill={DEAL_COLORS.Renewal} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export function CoachingFlags({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["coaching", filters], () => api.coaching(filters));
  const flags = data || [];
  return (
    <Card title="Coaching flags" subtitle="Reps whose activity mix doesn't match their pipeline motion">
      {flags.length === 0 ? (
        <div className="text-sm text-muted py-2">No coaching flags for this view.</div>
      ) : (
        <div>
          {flags.slice(0, 8).map((f, i) => (
            <div key={i} className="flex gap-3 py-2 border-b border-line last:border-0">
              <span
                className={`text-xs px-2 py-0.5 rounded font-medium self-start ${
                  f.severity === "high" ? "bg-red-100 text-red-800" : "bg-amber-100 text-amber-800"
                }`}
              >
                {f.severity}
              </span>
              <div className="flex-1">
                <div className="text-sm font-medium">
                  {f.rep_name} <span className="text-muted font-normal">· {f.team}</span>
                </div>
                <div className="text-sm">{f.label}</div>
                <div className="text-xs text-muted">{f.detail}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

export function UntouchedAccounts({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["untouched", filters], () => api.untouched(filters));
  const rows = data || [];
  return (
    <Card title="Untouched strategic accounts" subtitle="ARR ≥ $250k, no logged activity in 30+ days">
      {rows.length === 0 ? (
        <div className="text-sm text-muted py-2">No strategic accounts at risk. Good coverage.</div>
      ) : (
        <table className="w-full text-sm">
          <thead className="text-muted text-xs">
            <tr className="border-b border-line">
              <th className="text-left py-2">Account</th>
              <th className="text-left py-2">Owner</th>
              <th className="text-right py-2">ARR</th>
              <th className="text-right py-2">Days since touch</th>
              <th className="text-right py-2">Open opps</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.account_id} className="border-b border-line last:border-0">
                <td className="py-2">{r.account_name}</td>
                <td className="py-2 text-muted">{r.owner_name}</td>
                <td className="py-2 text-right">${Math.round(r.arr / 1000).toLocaleString()}k</td>
                <td className={`py-2 text-right ${r.days_since_touch >= 60 ? "text-red-600" : "text-amber-600"}`}>
                  {r.days_since_touch}
                </td>
                <td className="py-2 text-right">{r.open_opps}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

export function Leaderboard({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["leaderboard", filters], () => api.leaderboard(filters));
  const rows = data || [];
  return (
    <Card title="Rep leaderboard" subtitle="Activity, pipeline, won, forecast accuracy, coverage">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-muted text-xs">
            <tr className="border-b border-line">
              <th className="text-left py-2">Rep</th>
              <th className="text-left py-2">Team</th>
              <th className="text-right py-2">Activities</th>
              <th className="text-right py-2">Pipeline</th>
              <th className="text-right py-2">Won</th>
              <th className="text-right py-2">Forecast</th>
              <th className="text-right py-2">Coverage</th>
              <th className="text-right py-2">At-risk</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.rep_id} className="border-b border-line last:border-0">
                <td className="py-2">{r.rep_name}</td>
                <td className="py-2 text-muted">{r.team}</td>
                <td className="py-2 text-right">{r.activities.toLocaleString()}</td>
                <td className="py-2 text-right">${Math.round(r.pipeline / 1000).toLocaleString()}k</td>
                <td className="py-2 text-right">${Math.round(r.won / 1000).toLocaleString()}k</td>
                <td className="py-2 text-right">{r.forecast_accuracy_pct}%</td>
                <td className="py-2 text-right">{r.coverage_pct}%</td>
                <td className={`py-2 text-right ${r.at_risk_accounts > 2 ? "text-red-600" : "text-muted"}`}>
                  {r.at_risk_accounts}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
