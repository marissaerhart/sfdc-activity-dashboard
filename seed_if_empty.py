"""Pipeline velocity (days to close) and stage conversion funnel."""

from collections import defaultdict
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import DimOpportunity
from app.models.schemas import DealType, FilterParams, FunnelStage, VelocityByMotion
from app.services.queries import filtered_opps_query, window_start

STAGES = ["Prospecting", "Qualification", "Proposal", "Negotiation", "Closed-Won"]
DEAL_TYPES: list[DealType] = ["New", "Expansion", "Renewal"]


def velocity_by_motion(db: Session, filters: FilterParams) -> list[VelocityByMotion]:
    """Median days from CreatedDate to CloseDate for won opps, by deal type."""
    start = window_start(filters)
    rows = db.execute(
        select(DimOpportunity.deal_type, DimOpportunity.created_date, DimOpportunity.close_date)
        .where(
            DimOpportunity.is_won.is_(True),
            DimOpportunity.close_date.is_not(None),
            DimOpportunity.close_date >= start,
        )
    ).all()

    by_motion: dict[str, list[int]] = defaultdict(list)
    for deal_type, created, closed in rows:
        if deal_type and closed and created:
            days = (closed - created.date()).days
            if days >= 0:
                by_motion[deal_type].append(days)

    return [
        VelocityByMotion(
            deal_type=dt,
            median_days_to_close=int(median(by_motion[dt])) if by_motion[dt] else 0,
            sample_size=len(by_motion[dt]),
        )
        for dt in DEAL_TYPES
    ]


def funnel_data(db: Session, filters: FilterParams) -> list[FunnelStage]:
    """How many opps reached each stage, by deal type.

    Simplified for the scaffold: uses current StageName as the deepest stage
    reached. Production should join to OpportunityHistory — see CLAUDE.md.
    """
    opps = db.scalars(filtered_opps_query(filters)).all()

    counts: dict[str, dict[str, int]] = {
        stage: {dt: 0 for dt in DEAL_TYPES} for stage in STAGES
    }
    stage_index = {s: i for i, s in enumerate(STAGES)}

    for opp in opps:
        if not opp.deal_type or opp.deal_type not in DEAL_TYPES:
            continue
        # Find the deepest stage this opp reached
        if opp.is_won:
            deepest = len(STAGES) - 1
        elif opp.stage_name in stage_index:
            deepest = stage_index[opp.stage_name]
        else:
            continue
        # Count it as having reached every stage up to and including deepest
        for i in range(deepest + 1):
            counts[STAGES[i]][opp.deal_type] += 1

    return [
        FunnelStage(stage=stage, counts_by_motion=counts[stage])  # type: ignore[arg-type]
        for stage in STAGES
    ]
