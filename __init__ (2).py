"""Account coverage: who's been touched and who hasn't."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DimAccount, DimOpportunity, DimUser, FactActivity
from app.models.schemas import AccountCoverageRow, FilterParams
from app.services.queries import active_reps_query

STRATEGIC_ARR_THRESHOLD = Decimal(250_000)
STALE_DAYS_THRESHOLD = 30


def untouched_strategic_accounts(
    db: Session, filters: FilterParams, limit: int = 10
) -> list[AccountCoverageRow]:
    """High-ARR accounts (≥ $250k) with no logged activity in 30+ days."""
    reps = db.scalars(active_reps_query(filters)).all()
    if not reps:
        return []
    rep_lookup = {r.user_id: r for r in reps}
    rep_ids = list(rep_lookup.keys())

    accounts = db.scalars(
        select(DimAccount).where(
            DimAccount.owner_id.in_(rep_ids),
            DimAccount.arr >= STRATEGIC_ARR_THRESHOLD,
        )
    ).all()
    if not accounts:
        return []

    account_ids = [a.account_id for a in accounts]

    # Last touch on the Account directly (extending to contacts/opps left for production —
    # see CLAUDE.md note about unioning Account/Contact/Opportunity activity).
    last_touch_rows = db.execute(
        select(FactActivity.what_id, func.max(FactActivity.activity_date))
        .where(FactActivity.what_id.in_(account_ids))
        .group_by(FactActivity.what_id)
    ).all()
    last_touch_map: dict[str, date] = {row[0]: row[1] for row in last_touch_rows if row[1]}

    # Open opp counts per account
    open_opps_rows = db.execute(
        select(DimOpportunity.account_id, func.count())
        .where(
            DimOpportunity.account_id.in_(account_ids),
            DimOpportunity.is_closed.is_(False),
        )
        .group_by(DimOpportunity.account_id)
    ).all()
    open_opps_map = {row[0]: row[1] for row in open_opps_rows}

    today = date.today()
    rows: list[AccountCoverageRow] = []
    for acct in accounts:
        last = last_touch_map.get(acct.account_id)
        days_since = (today - last).days if last else 9999
        if days_since < STALE_DAYS_THRESHOLD:
            continue
        rep = rep_lookup.get(acct.owner_id)
        rows.append(
            AccountCoverageRow(
                account_id=acct.account_id,
                account_name=acct.name,
                owner_name=rep.name if rep else "—",
                arr=acct.arr or Decimal(0),
                days_since_touch=min(days_since, 999),
                open_opps=open_opps_map.get(acct.account_id, 0),
            )
        )

    rows.sort(key=lambda r: r.arr, reverse=True)
    return rows[:limit]
