"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, Query

from app.models.schemas import ActivityCategory, DealType, FilterParams


def filter_params(
    team: Annotated[str | None, Query()] = None,
    rep_id: Annotated[str | None, Query()] = None,
    days: Annotated[int, Query(ge=1, le=365)] = 90,
    activity_type: Annotated[ActivityCategory | None, Query()] = None,
    family: Annotated[str | None, Query()] = None,
    deal_type: Annotated[DealType | None, Query()] = None,
) -> FilterParams:
    return FilterParams(
        team=team,
        rep_id=rep_id,
        days=days,
        activity_type=activity_type,
        family=family,
        deal_type=deal_type,
    )


FilterDep = Annotated[FilterParams, Depends(filter_params)]
