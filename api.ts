import useSWR from "swr";
import { api, type FilterParams } from "../lib/api";

const fmtMoney = (n: number) => `$${Math.round(n / 1000).toLocaleString()}k`;

export default function KpiTiles({ filters }: { filters: FilterParams }) {
  const { data } = useSWR(["kpis", filters], () => api.kpis(filters));

  const tiles = [
    { label: "Activities", value: data ? data.total_activities.toLocaleString() : "—", sub: data ? `${data.rep_count} reps · ${data.weeks_in_window}w` : "" },
    { label: "Per rep / week", value: data ? data.activities_per_rep_per_week : "—", sub: "activities per rep" },
    { label: "Pipeline created", value: data ? fmtMoney(data.pipeline_created) : "—", sub: "" },
    { label: "Closed-won", value: data ? fmtMoney(data.closed_won) : "—", sub: "" },
    { label: "Forecast accuracy", value: data ? `${data.forecast_accuracy_pct}%` : "—", sub: "closed vs committed" },
    { label: "Account coverage", value: data ? `${data.account_coverage_pct}%` : "—", sub: data ? `${data.at_risk_accounts} at-risk` : "" },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
      {tiles.map((t) => (
        <div key={t.label} className="bg-white border border-line rounded-md p-4">
          <div className="text-xs text-muted">{t.label}</div>
          <div className="text-2xl font-medium mt-1">{t.value}</div>
          <div className="text-xs text-muted mt-1">{t.sub}</div>
        </div>
      ))}
    </div>
  );
}
