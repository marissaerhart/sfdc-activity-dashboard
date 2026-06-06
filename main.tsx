import useSWR from "swr";
import { api, type FilterParams } from "../lib/api";

interface Props {
  filters: FilterParams;
  onChange: (next: Partial<FilterParams>) => void;
}

export default function FilterBar({ filters, onChange }: Props) {
  const { data: options } = useSWR("filter-options", api.filterOptions);

  if (!options) return <div className="h-10" />;

  const select = (label: string, value: string | undefined, onSelect: (v: string | undefined) => void, opts: string[]) => (
    <div className="flex-1 min-w-[110px]">
      <label className="block text-xs text-muted mb-1">{label}</label>
      <select
        className="w-full border border-line rounded px-2 py-1.5 text-sm bg-white"
        value={value ?? ""}
        onChange={(e) => onSelect(e.target.value || undefined)}
      >
        <option value="">All</option>
        {opts.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
      </select>
    </div>
  );

  return (
    <div className="flex flex-wrap gap-3 mb-6">
      {select("Team", filters.team, (v) => onChange({ team: v, rep_id: undefined }), options.teams)}
      <div className="flex-1 min-w-[110px]">
        <label className="block text-xs text-muted mb-1">Date range</label>
        <select
          className="w-full border border-line rounded px-2 py-1.5 text-sm bg-white"
          value={String(filters.days ?? 90)}
          onChange={(e) => onChange({ days: Number(e.target.value) })}
        >
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
          <option value="180">Last 6 months</option>
        </select>
      </div>
      {select("Activity type", filters.activity_type, (v) => onChange({ activity_type: v as FilterParams["activity_type"] }), options.activity_types)}
      {select("Product family", filters.family, (v) => onChange({ family: v }), options.families)}
      {select("Deal type", filters.deal_type, (v) => onChange({ deal_type: v as FilterParams["deal_type"] }), options.deal_types)}
    </div>
  );
}
