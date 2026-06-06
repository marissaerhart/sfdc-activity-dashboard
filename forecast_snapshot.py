"""Activity-centric aggregations: weekly volume, per-rep mix."""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import DimUser, FactActivity
from app.models.schemas import FilterParams, RepActivityMix, WeeklyVolumePoint
from app.services.queries import (
    active_reps_query,
    filtered_activities_query,
    window_start,
)


def weekly_volume(db: Session, filters: FilterParams) -> list[WeeklyVolumePoint]:
    activities = db.scalars(filtered_activities_query(filters)).all()

    start = window_start(filters)
    # Bucket each activity by ISO week-start (Monday)
    by_week: dict[date, dict[str, int]] = defaultdict(
        lambda: {"Call": 0, "Email": 0, "Meeting": 0, "Task": 0}
    )
    for a in activities:
        ws = a.activity_date - timedelta(days=a.activity_date.weekday())
        if ws < start:
            ws = start
        by_week[ws][a.activity_category] += 1

    return [
        WeeklyVolumePoint(
            week_start=ws,
            calls=counts["Call"],
            emails=counts["Email"],
            meetings=counts["Meeting"],
            tasks=counts["Task"],
        )
        for ws, counts in sorted(by_week.items())
    ]


def rep_activity_mix(
    db: Session, filters: FilterParams, limit: int = 10
) -> list[RepActivityMix]:
    reps = db.scalars(active_reps_query(filters)).all()
    if not reps:
        return []
    rep_lookup = {r.user_id: r for r in reps}

    activities = db.scalars(filtered_activities_query(filters)).all()
    by_rep: dict[str, dict[str, int]] = defaultdict(
        lambda: {"Call": 0, "Email": 0, "Meeting": 0, "Task": 0}
    )
    for a in activities:
        if a.owner_id in rep_lookup:
            by_rep[a.owner_id][a.activity_category] += 1

    rows = []
    for rep_id, counts in by_rep.items():
        total = sum(counts.values())
        if total == 0:
            continue
        rep = rep_lookup[rep_id]
        rows.append(
            RepActivityMix(
                rep_id=rep_id,
                rep_name=rep.name,
                team=rep.role_name or "—",
                calls_pct=round(counts["Call"] / total * 100),
                emails_pct=round(counts["Email"] / total * 100),
                meetings_pct=round(counts["Meeting"] / total * 100),
                tasks_pct=round(counts["Task"] / total * 100),
                total_activities=total,
            )
        )
    rows.sort(key=lambda r: r.total_activities, reverse=True)
    return rows[:limit]
