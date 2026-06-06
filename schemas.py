"""Shared query builders that apply FilterParams to fact/dim queries."""

from datetime import date, timedelta

from sqlalchemy import Select, and_, select
from sqlalchemy.orm import Session

from app.db.models import DimOpportunity, DimUser, FactActivity
from app.models.schemas import FilterParams


def window_start(filters: FilterParams) -> date:
    return date.today() - timedelta(days=filters.days)


def active_reps_query(filters: FilterParams) -> Select[tuple[DimUser]]:
    q = select(DimUser).where(DimUser.is_active.is_(True))
    if filters.team:
        q = q.where(DimUser.role_name == filters.team)
    if filters.rep_id:
        q = q.where(DimUser.user_id == filters.rep_id)
    return q


def filtered_activities_query(filters: FilterParams) -> Select[tuple[FactActivity]]:
    """Activities scoped by team, rep, date window, and activity type."""
    start = window_start(filters)
    q = select(FactActivity).where(FactActivity.activity_date >= start)
    if filters.activity_type:
        q = q.where(FactActivity.activity_category == filters.activity_type)
    if filters.team or filters.rep_id:
        # Join to dim_user to filter by role/rep
        q = q.join(DimUser, FactActivity.owner_id == DimUser.user_id)
        if filters.team:
            q = q.where(DimUser.role_name == filters.team)
        if filters.rep_id:
            q = q.where(DimUser.user_id == filters.rep_id)
    return q


def filtered_opps_query(filters: FilterParams) -> Select[tuple[DimOpportunity]]:
    """Opps scoped by team, rep, date window (on CreatedDate), and deal type."""
    start = window_start(filters)
    q = select(DimOpportunity).where(DimOpportunity.created_date >= start)
    if filters.deal_type:
        q = q.where(DimOpportunity.deal_type == filters.deal_type)
    if filters.team or filters.rep_id:
        q = q.join(DimUser, DimOpportunity.owner_id == DimUser.user_id)
        if filters.team:
            q = q.where(DimUser.role_name == filters.team)
        if filters.rep_id:
            q = q.where(DimUser.user_id == filters.rep_id)
    return q


def count_active_reps(db: Session, filters: FilterParams) -> int:
    return len(db.scalars(active_reps_query(filters)).all())


__all__ = [
    "active_reps_query",
    "and_",
    "count_active_reps",
    "filtered_activities_query",
    "filtered_opps_query",
    "window_start",
]
