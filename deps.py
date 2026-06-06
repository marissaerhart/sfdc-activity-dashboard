"""Product family attribution.

Uses proportional allocation: an activity on an opp counts as
(family_share * 1) for each family the opp's line items touch.

This module is the single source of truth for "what family did this activity
support" — see CLAUDE.md for why we chose proportional over dominant-family.
"""

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import DimOpportunity, DimProduct, OpportunityLineItem
from app.models.schemas import FamilyMixPoint, FilterParams
from app.services.queries import (
    active_reps_query,
    filtered_activities_query,
    filtered_opps_query,
)


def _family_shares_by_opp(db: Session) -> dict[str, dict[str, float]]:
    """For every opp, return {family: share_of_total_amount}."""
    rows = db.execute(
        select(
            OpportunityLineItem.opportunity_id,
            DimProduct.family,
            OpportunityLineItem.total_price,
        ).join(DimProduct, OpportunityLineItem.product_id == DimProduct.product_id)
    ).all()

    totals: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for opp_id, family, price in rows:
        if family:
            totals[opp_id][family] += price

    shares: dict[str, dict[str, float]] = {}
    for opp_id, fam_totals in totals.items():
        total = sum(fam_totals.values())
        if total > 0:
            shares[opp_id] = {f: float(v / total) for f, v in fam_totals.items()}
    return shares


def family_mix_by_rep(
    db: Session,
    filters: FilterParams,
    mode: str = "activities",
    limit: int = 10,
) -> list[FamilyMixPoint]:
    """mode in {'activities', 'pipeline', 'won'}."""
    reps = db.scalars(active_reps_query(filters)).all()
    if not reps:
        return []
    rep_lookup = {r.user_id: r for r in reps}
    rep_ids = set(rep_lookup.keys())

    shares = _family_shares_by_opp(db)

    by_rep_fam: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    if mode == "activities":
        activities = db.scalars(filtered_activities_query(filters)).all()
        for a in activities:
            if a.owner_id not in rep_ids or not a.what_id:
                continue
            opp_shares = shares.get(a.what_id)
            if not opp_shares:
                continue
            for fam, share in opp_shares.items():
                by_rep_fam[a.owner_id][fam] += share
    elif mode == "pipeline":
        opps = db.scalars(filtered_opps_query(filters)).all()
        for opp in opps:
            if opp.owner_id not in rep_ids or opp.amount is None:
                continue
            opp_shares = shares.get(opp.opportunity_id, {})
            for fam, share in opp_shares.items():
                by_rep_fam[opp.owner_id][fam] += float(opp.amount) * share
    elif mode == "won":
        opps = db.scalars(filtered_opps_query(filters).where(DimOpportunity.is_won.is_(True))).all()
        for opp in opps:
            if opp.owner_id not in rep_ids or opp.amount is None:
                continue
            opp_shares = shares.get(opp.opportunity_id, {})
            for fam, share in opp_shares.items():
                by_rep_fam[opp.owner_id][fam] += float(opp.amount) * share
    else:
        raise ValueError(f"Unknown family mix mode: {mode}")

    # Convert to percentage shares per rep
    points = []
    for rep_id, fam_totals in by_rep_fam.items():
        total = sum(fam_totals.values())
        if total == 0:
            continue
        rep = rep_lookup[rep_id]
        points.append(
            FamilyMixPoint(
                rep_id=rep_id,
                rep_name=rep.name,
                shares={f: round(v / total * 100) for f, v in fam_totals.items()},
            )
        )
    points.sort(key=lambda p: sum(p.shares.values()), reverse=True)
    return points[:limit]
