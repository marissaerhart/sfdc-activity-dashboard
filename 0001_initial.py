"""Pydantic schemas — the contract between API and frontend.

Keep these stable. The frontend's TypeScript types in
frontend/src/lib/api.ts mirror these.
"""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

ActivityCategory = Literal["Call", "Email", "Meeting", "Task"]
DealType = Literal["New", "Expansion", "Renewal"]
ForecastOutcome = Literal["OnTime", "Slipped", "Lost", "WonLate", "Open"]


class FilterParams(BaseModel):
    """Common filter set accepted by every analytics endpoint."""

    team: str | None = None
    rep_id: str | None = None
    days: int = Field(default=90, ge=1, le=365)
    activity_type: ActivityCategory | None = None
    family: str | None = None
    deal_type: DealType | None = None


class KpiSummary(BaseModel):
    total_activities: int
    activities_per_rep_per_week: float
    pipeline_created: Decimal
    closed_won: Decimal
    forecast_accuracy_pct: int
    account_coverage_pct: int
    at_risk_accounts: int
    rep_count: int
    weeks_in_window: int


class WeeklyVolumePoint(BaseModel):
    week_start: date
    calls: int
    emails: int
    meetings: int
    tasks: int


class RepActivityMix(BaseModel):
    rep_id: str
    rep_name: str
    team: str
    calls_pct: int
    emails_pct: int
    meetings_pct: int
    tasks_pct: int
    total_activities: int


class FamilyMixPoint(BaseModel):
    rep_id: str
    rep_name: str
    shares: dict[str, int]  # family -> percent


class DealMixPoint(BaseModel):
    rep_id: str
    rep_name: str
    new_pct: int
    expansion_pct: int
    renewal_pct: int


class FunnelStage(BaseModel):
    stage: str
    counts_by_motion: dict[DealType, int]


class VelocityByMotion(BaseModel):
    deal_type: DealType
    median_days_to_close: int
    sample_size: int


class CoachingFlag(BaseModel):
    rep_id: str
    rep_name: str
    team: str
    severity: Literal["high", "medium", "low"]
    label: str
    detail: str


class ForecastRepRow(BaseModel):
    rep_id: str
    rep_name: str
    committed: Decimal
    actual: Decimal
    accuracy_pct: int
    slipped: Decimal
    bias: Literal["Accurate", "Sandbags", "Mild high", "Forecasts high"]


class CoverageBucket(BaseModel):
    label: str
    account_count: int


class AccountCoverageRow(BaseModel):
    account_id: str
    account_name: str
    owner_name: str
    arr: Decimal
    days_since_touch: int
    open_opps: int


class ScatterPoint(BaseModel):
    rep_id: str
    rep_name: str
    activities: int
    pipeline_dollars: Decimal


class LeaderboardRow(BaseModel):
    rep_id: str
    rep_name: str
    team: str
    activities: int
    pipeline: Decimal
    won: Decimal
    forecast_accuracy_pct: int
    coverage_pct: int
    at_risk_accounts: int
