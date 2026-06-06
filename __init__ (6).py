"""Dashboard API routers. Routes are deliberately thin — logic lives in services/."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import FilterDep
from app.db.session import get_db
from app.models.schemas import (
    AccountCoverageRow,
    CoachingFlag,
    FamilyMixPoint,
    FunnelStage,
    KpiSummary,
    LeaderboardRow,
    RepActivityMix,
    VelocityByMotion,
    WeeklyVolumePoint,
)
from app.services.activities import rep_activity_mix, weekly_volume
from app.services.coaching_flags import coaching_flags
from app.services.coverage import untouched_strategic_accounts
from app.services.family_attribution import family_mix_by_rep
from app.services.kpis import compute_kpis
from app.services.leaderboard import leaderboard
from app.services.velocity_funnel import funnel_data, velocity_by_motion

DbDep = Annotated[Session, Depends(get_db)]

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/kpis", response_model=KpiSummary)
def kpis_endpoint(db: DbDep, filters: FilterDep) -> KpiSummary:
    return compute_kpis(db, filters)


@router.get("/volume", response_model=list[WeeklyVolumePoint])
def volume_endpoint(db: DbDep, filters: FilterDep) -> list[WeeklyVolumePoint]:
    return weekly_volume(db, filters)


@router.get("/activity-mix", response_model=list[RepActivityMix])
def activity_mix_endpoint(db: DbDep, filters: FilterDep) -> list[RepActivityMix]:
    return rep_activity_mix(db, filters)


@router.get("/family-mix", response_model=list[FamilyMixPoint])
def family_mix_endpoint(
    db: DbDep,
    filters: FilterDep,
    mode: Annotated[Literal["activities", "pipeline", "won"], Query()] = "activities",
) -> list[FamilyMixPoint]:
    return family_mix_by_rep(db, filters, mode=mode)


@router.get("/velocity", response_model=list[VelocityByMotion])
def velocity_endpoint(db: DbDep, filters: FilterDep) -> list[VelocityByMotion]:
    return velocity_by_motion(db, filters)


@router.get("/funnel", response_model=list[FunnelStage])
def funnel_endpoint(db: DbDep, filters: FilterDep) -> list[FunnelStage]:
    return funnel_data(db, filters)


@router.get("/coaching", response_model=list[CoachingFlag])
def coaching_endpoint(db: DbDep, filters: FilterDep) -> list[CoachingFlag]:
    return coaching_flags(db, filters)


@router.get("/coverage/untouched", response_model=list[AccountCoverageRow])
def coverage_untouched_endpoint(
    db: DbDep, filters: FilterDep
) -> list[AccountCoverageRow]:
    return untouched_strategic_accounts(db, filters)


@router.get("/leaderboard", response_model=list[LeaderboardRow])
def leaderboard_endpoint(db: DbDep, filters: FilterDep) -> list[LeaderboardRow]:
    return leaderboard(db, filters)
