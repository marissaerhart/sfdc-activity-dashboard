"""Coaching flags — pattern detection for reps whose activity doesn't match their motion.

Each flag is a hypothesis, not a verdict. See CLAUDE.md for rollout guidance.
"""

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import DimOpportunity, DimUser, FactActivity
from app.models.schemas import CoachingFlag, FilterParams
from app.services.queries import (
    active_reps_query,
    filtered_activities_query,
    filtered_opps_query,
    window_start,
)


def coaching_flags(db: Session, filters: FilterParams) -> list[CoachingFlag]:
    reps = db.scalars(active_reps_query(filters)).all()
    if not reps:
        return []
    rep_lookup = {r.user_id: r for r in reps}

    # Activity counts and mix per rep
    by_rep_act: dict[str, dict[str, int]] = defaultdict(
        lambda: {"Call": 0, "Email": 0, "Meeting": 0, "Task": 0}
    )
    for a in db.scalars(filtered_activities_query(filters)).all():
        if a.owner_id in rep_lookup:
            by_rep_act[a.owner_id][a.activity_category] += 1

    # Pipeline by deal type per rep
    by_rep_deal: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for opp in db.scalars(filtered_opps_query(filters)).all():
        if opp.owner_id in rep_lookup and opp.amount and opp.deal_type:
            by_rep_deal[opp.owner_id][opp.deal_type] += opp.amount

    weeks = max(1, round(filters.days / 7))
    flags: list[CoachingFlag] = []

    for rep_id, rep in rep_lookup.items():
        acts = by_rep_act[rep_id]
        total_acts = sum(acts.values())
        if total_acts < 30:  # not enough signal
            continue

        deal_totals = by_rep_deal.get(rep_id, {})
        deal_sum = sum(deal_totals.values())
        if deal_sum == 0:
            continue

        new_share = float(deal_totals.get("New", 0)) / float(deal_sum)
        exp_share = float(deal_totals.get("Expansion", 0)) / float(deal_sum)
        ren_share = float(deal_totals.get("Renewal", 0)) / float(deal_sum)

        call_share = acts["Call"] / total_acts
        meeting_share = acts["Meeting"] / total_acts
        email_share = acts["Email"] / total_acts

        # Flag 1: heavy new-logo pipeline with low call/meeting activity
        if new_share > 0.5 and (call_share + meeting_share) < 0.30:
            flags.append(
                CoachingFlag(
                    rep_id=rep_id,
                    rep_name=rep.name,
                    team=rep.role_name or "—",
                    severity="high",
                    label="Under-calling for new logo",
                    detail=(
                        f"{round(new_share * 100)}% of pipeline is new business, but only "
                        f"{round((call_share + meeting_share) * 100)}% of activity is calls + "
                        "meetings. New logo motion typically needs 50%+."
                    ),
                )
            )

        # Flag 2: renewal-heavy book with surprisingly high activity volume
        if ren_share > 0.5 and total_acts / weeks > 80:
            flags.append(
                CoachingFlag(
                    rep_id=rep_id,
                    rep_name=rep.name,
                    team=rep.role_name or "—",
                    severity="medium",
                    label="High activity for renewal-heavy book",
                    detail=(
                        f"Pipeline is {round(ren_share * 100)}% renewal yet logging "
                        f"{round(total_acts / weeks)} activities/week. Either over-servicing, "
                        "or new/expansion work is going unattributed."
                    ),
                )
            )

        # Flag 3: expansion book that's email-dominant
        if exp_share > 0.4 and email_share > 0.55:
            flags.append(
                CoachingFlag(
                    rep_id=rep_id,
                    rep_name=rep.name,
                    team=rep.role_name or "—",
                    severity="medium",
                    label="Email-dominant on expansion book",
                    detail=(
                        f"{round(exp_share * 100)}% expansion pipeline, but "
                        f"{round(email_share * 100)}% of activity is email. Expansion typically "
                        "converts faster with meetings."
                    ),
                )
            )

    severity_order = {"high": 0, "medium": 1, "low": 2}
    flags.sort(key=lambda f: severity_order[f.severity])
    return flags
