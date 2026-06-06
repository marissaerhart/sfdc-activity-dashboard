import FilterBar from "../components/FilterBar";
import KpiTiles from "../components/KpiTiles";
import {
  ActivityMixChart,
  CoachingFlags,
  FamilyMixChart,
  FunnelChart,
  Leaderboard,
  UntouchedAccounts,
  VolumeChart,
} from "../components/charts";
import { useFilters } from "../lib/useFilters";

export default function Dashboard() {
  const [filters, setFilters] = useFilters();

  return (
    <div className="max-w-7xl mx-auto p-6">
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Sales Rep Activity Dashboard</h1>
        <p className="text-sm text-muted">
          Logged activities from Salesforce, broken down by team, rep, motion, and product family.
        </p>
      </header>

      <FilterBar filters={filters} onChange={setFilters} />
      <KpiTiles filters={filters} />

      <VolumeChart filters={filters} />
      <FunnelChart filters={filters} />
      <FamilyMixChart filters={filters} />
      <ActivityMixChart filters={filters} />
      <CoachingFlags filters={filters} />
      <UntouchedAccounts filters={filters} />
      <Leaderboard filters={filters} />
    </div>
  );
}
