"""KPI summary service — top of dashboard numbers."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db.models import DimAccount, DimOpportunity, DimUser, FactActivity
from app.models.schemas import FilterParams, KpiSummary
from app.services.queries import (
    active_reps_query,
    filtered_activities_query,
    filtered_opps_query,
    window_start,
)


def compute_kpis(db: Session, filters: FilterParams) -> KpiSummary:
    reps = db.scalars(active_reps_query(filters)).all()
    rep_count = len(reps)
    rep_ids = [r.user_id for r in reps]

    weeks = max(1, round(filters.days / 7))

    activity_count = db.scalar(
        select(func.count()).select_from(filtered_activities_query(filters).subquery())
    ) or 0

    opps_subq = filtered_opps_query(filters).subquery()
    pipeline = db.scalar(
        select(func.coalesce(func.sum(opps_subq.c.amount), 0))
    ) or Decimal(0)

    closed_won = _closed_won_in_window(db, filters, rep_ids)
    forecast_accuracy = _forecast_accuracy_pct(db, filters, rep_ids)
    coverage_pct, at_risk = _coverage_stats(db, filters, rep_ids)

    return KpiSummary(
        total_activities=activity_count,
        activities_per_rep_per_week=round(activity_count / (rep_count * weeks), 1)
        if rep_count
        else 0.0,
        pipeline_created=Decimal(pipeline),
        closed_won=closed_won,
        forecast_accuracy_pct=forecast_accuracy,
        account_coverage_pct=coverage_pct,
        at_risk_accounts=at_risk,
        rep_count=rep_count,
        weeks_in_window=weeks,
    )


def _closed_won_in_window(
    db: Session, filters: FilterParams, rep_ids: list[str]
) -> Decimal:
    if not rep_ids:
        return Decimal(0)
    start = window_start(filters)
    q = select(func.coalesce(func.sum(DimOpportunity.amount), 0)).where(
        DimOpportunity.is_won.is_(True),
        DimOpportunity.close_date >= start,
        DimOpportunity.owner_id.in_(rep_ids),
    )
    if filters.deal_type:
        q = q.where(DimOpportunity.deal_type == filters.deal_type)
    result = db.scalar(q)
    return Decimal(result or 0)


def _forecast_accuracy_pct(
    db: Session, filters: FilterParams, rep_ids: list[str]
) -> int:
    """Closed-on-time / committed, expressed as percent.

    Uses a simplified definition here for the seed-data scaffold: among opps that
    had a CloseDate in the window, what share closed-won by that date.
    The forecast_snapshot table is the production path — see forecast service.
    """
    if not rep_ids:
        return 0
    start = window_start(filters)
    today = date.today()
    q = select(
        func.coalesce(func.sum(DimOpportunity.amount), 0),
        func.coalesce(
            func.sum(
                case(
                    (DimOpportunity.is_won.is_(True), DimOpportunity.amount),
                    else_=0,
                )
            ),
            0,
        ),
    ).where(
        DimOpportunity.close_date >= start,
        DimOpportunity.close_date <= today,
        DimOpportunity.owner_id.in_(rep_ids),
    )
    if filters.deal_type:
        q = q.where(DimOpportunity.deal_type == filters.deal_type)
    row = db.execute(q).one()
    committed, won = Decimal(row[0] or 0), Decimal(row[1] or 0)
    return round(won / committed * 100) if committed else 0


def _coverage_stats(
    db: Session, filters: FilterParams, rep_ids: list[str]
) -> tuple[int, int]:
    """Account coverage percent + at-risk count (ARR >= 250k, no touch in 30d)."""
    if not rep_ids:
        return 0, 0
    accounts = db.scalars(
        select(DimAccount).where(DimAccount.owner_id.in_(rep_ids))
    ).all()
    if not accounts:
        return 0, 0

    # Build last-touch map: any activity with what_id = account_id within window
    cutoff = date.today() - timedelta(days=filters.days)
    last_touches = dict(
        db.execute(
            select(FactActivity.what_id, func.max(FactActivity.activity_date))
            .where(
                FactActivity.what_id.in_([a.account_id for a in accounts]),
                FactActivity.activity_date >= cutoff,
            )
            .group_by(FactActivity.what_id)
        ).all()
    )

    touched = sum(1 for a in accounts if a.account_id in last_touches)
    coverage_pct = round(touched / len(accounts) * 100)

    today = date.today()
    at_risk = 0
    for a in accounts:
        if a.arr and a.arr >= Decimal(250_000):
            last = last_touches.get(a.account_id)
            days_since = (today - last).days if last else 9999
            if days_since >= 30:
                at_risk += 1

    return coverage_pct, at_risk
