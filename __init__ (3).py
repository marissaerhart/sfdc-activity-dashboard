"""Rep leaderboard — the bottom-of-dashboard summary table."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db.models import DimAccount, DimOpportunity, FactActivity
from app.models.schemas import FilterParams, LeaderboardRow
from app.services.queries import (
    active_reps_query,
    filtered_activities_query,
    window_start,
)


def leaderboard(db: Session, filters: FilterParams) -> list[LeaderboardRow]:
    reps = db.scalars(active_reps_query(filters)).all()
    if not reps:
        return []

    activities_by_rep: dict[str, int] = defaultdict(int)
    for a in db.scalars(filtered_activities_query(filters)).all():
        activities_by_rep[a.owner_id] += 1

    start = window_start(filters)
    rep_ids = [r.user_id for r in reps]

    # Pipeline created in window
    pipeline_rows = db.execute(
        select(DimOpportunity.owner_id, func.coalesce(func.sum(DimOpportunity.amount), 0))
        .where(
            DimOpportunity.owner_id.in_(rep_ids),
            DimOpportunity.created_date >= start,
        )
        .group_by(DimOpportunity.owner_id)
    ).all()
    pipeline_by_rep: dict[str, Decimal] = {row[0]: Decimal(row[1]) for row in pipeline_rows}

    # Won in window
    won_rows = db.execute(
        select(DimOpportunity.owner_id, func.coalesce(func.sum(DimOpportunity.amount), 0))
        .where(
            DimOpportunity.owner_id.in_(rep_ids),
            DimOpportunity.is_won.is_(True),
            DimOpportunity.close_date >= start,
        )
        .group_by(DimOpportunity.owner_id)
    ).all()
    won_by_rep: dict[str, Decimal] = {row[0]: Decimal(row[1]) for row in won_rows}

    # Simplified forecast accuracy per rep: closed-won / committed-in-window
    today = date.today()
    forecast_rows = db.execute(
        select(
            DimOpportunity.owner_id,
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
        )
        .where(
            DimOpportunity.owner_id.in_(rep_ids),
            DimOpportunity.close_date >= start,
            DimOpportunity.close_date <= today,
        )
        .group_by(DimOpportunity.owner_id)
    ).all()
    forecast_by_rep: dict[str, tuple[Decimal, Decimal]] = {
        row[0]: (Decimal(row[1]), Decimal(row[2])) for row in forecast_rows
    }

    # Coverage and at-risk counts per rep
    coverage_by_rep, at_risk_by_rep = _coverage_per_rep(db, rep_ids, filters.days)

    rows: list[LeaderboardRow] = []
    for rep in reps:
        committed, actual = forecast_by_rep.get(rep.user_id, (Decimal(0), Decimal(0)))
        forecast_pct = round(actual / committed * 100) if committed else 0
        rows.append(
            LeaderboardRow(
                rep_id=rep.user_id,
                rep_name=rep.name,
                team=rep.role_name or "—",
                activities=activities_by_rep.get(rep.user_id, 0),
                pipeline=pipeline_by_rep.get(rep.user_id, Decimal(0)),
                won=won_by_rep.get(rep.user_id, Decimal(0)),
                forecast_accuracy_pct=forecast_pct,
                coverage_pct=coverage_by_rep.get(rep.user_id, 0),
                at_risk_accounts=at_risk_by_rep.get(rep.user_id, 0),
            )
        )

    rows.sort(key=lambda r: r.activities, reverse=True)
    return rows


def _coverage_per_rep(
    db: Session, rep_ids: list[str], days: int
) -> tuple[dict[str, int], dict[str, int]]:
    accounts = db.scalars(
        select(DimAccount).where(DimAccount.owner_id.in_(rep_ids))
    ).all()
    if not accounts:
        return {}, {}

    cutoff = date.today() - timedelta(days=days)
    account_ids = [a.account_id for a in accounts]
    last_rows = db.execute(
        select(FactActivity.what_id, func.max(FactActivity.activity_date))
        .where(
            FactActivity.what_id.in_(account_ids),
            FactActivity.activity_date >= cutoff,
        )
        .group_by(FactActivity.what_id)
    ).all()
    touched_set = {row[0] for row in last_rows}

    by_rep_total: dict[str, int] = defaultdict(int)
    by_rep_touched: dict[str, int] = defaultdict(int)
    by_rep_at_risk: dict[str, int] = defaultdict(int)
    today = date.today()
    last_map = {row[0]: row[1] for row in last_rows}

    for acct in accounts:
        by_rep_total[acct.owner_id] += 1
        if acct.account_id in touched_set:
            by_rep_touched[acct.owner_id] += 1
        if acct.arr and acct.arr >= Decimal(250_000):
            last = last_map.get(acct.account_id)
            days_since = (today - last).days if last else 9999
            if days_since >= 30:
                by_rep_at_risk[acct.owner_id] += 1

    coverage_pct = {
        rid: round(by_rep_touched.get(rid, 0) / by_rep_total[rid] * 100)
        for rid in by_rep_total
    }
    return coverage_pct, dict(by_rep_at_risk)
