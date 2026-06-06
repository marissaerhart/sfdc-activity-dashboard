"""Pull data from Salesforce into the warehouse.

Maps directly to the SOQL queries in the previous step of this project.
Idempotent: re-runs upsert by primary key.

Usage:
    python -m app.ingestion.salesforce_pull --since=90d
    python -m app.ingestion.salesforce_pull --since=2025-01-01
"""

from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta
from decimal import Decimal

from simple_salesforce import Salesforce
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import (
    DimAccount,
    DimOpportunity,
    DimProduct,
    DimUser,
    FactActivity,
    IngestionRun,
    OpportunityLineItem,
)
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

# Mapping from Salesforce Opportunity.Type values to our normalized deal types.
# Adjust to match your org's picklist. See CLAUDE.md.
DEAL_TYPE_MAP = {
    "New Business": "New",
    "New Logo": "New",
    "New Customer": "New",
    "Existing Business": "Expansion",
    "Expansion": "Expansion",
    "Upsell": "Expansion",
    "Cross-sell": "Expansion",
    "Renewal": "Renewal",
}


def _connect() -> Salesforce:
    settings = get_settings()
    if not settings.salesforce_configured:
        raise RuntimeError(
            "Salesforce credentials not configured. Set SF_USERNAME, SF_PASSWORD, "
            "and SF_SECURITY_TOKEN in .env, or use the seed data instead."
        )
    return Salesforce(
        username=settings.sf_username,
        password=settings.sf_password,
        security_token=settings.sf_security_token,
        domain=settings.sf_domain,
    )


def pull_users(sf: Salesforce, db: Session) -> int:
    q = """
        SELECT Id, Name, Email, UserRoleId, UserRole.Name, ManagerId, IsActive
        FROM User
        WHERE IsActive = TRUE AND UserType = 'Standard'
    """
    records = sf.query_all(q)["records"]
    for r in records:
        stmt = pg_insert(DimUser).values(
            user_id=r["Id"],
            name=r["Name"],
            email=r.get("Email"),
            role_name=(r.get("UserRole") or {}).get("Name"),
            manager_id=r.get("ManagerId"),
            is_active=r["IsActive"],
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_id"],
            set_={
                "name": stmt.excluded.name,
                "email": stmt.excluded.email,
                "role_name": stmt.excluded.role_name,
                "manager_id": stmt.excluded.manager_id,
                "is_active": stmt.excluded.is_active,
            },
        )
        db.execute(stmt)
    return len(records)


def pull_accounts(sf: Salesforce, db: Session) -> int:
    q = """
        SELECT Id, Name, OwnerId, AnnualRevenue, Industry, CreatedDate
        FROM Account
        WHERE IsDeleted = FALSE
    """
    records = sf.query_all(q)["records"]
    for r in records:
        stmt = pg_insert(DimAccount).values(
            account_id=r["Id"],
            name=r["Name"],
            owner_id=r["OwnerId"],
            arr=Decimal(r["AnnualRevenue"]) if r.get("AnnualRevenue") else None,
            industry=r.get("Industry"),
            created_date=_parse_dt(r.get("CreatedDate")),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["account_id"],
            set_={
                "name": stmt.excluded.name,
                "owner_id": stmt.excluded.owner_id,
                "arr": stmt.excluded.arr,
            },
        )
        db.execute(stmt)
    return len(records)


def pull_products(sf: Salesforce, db: Session) -> int:
    q = "SELECT Id, Name, Family FROM Product2 WHERE IsActive = TRUE"
    records = sf.query_all(q)["records"]
    for r in records:
        stmt = pg_insert(DimProduct).values(
            product_id=r["Id"], name=r["Name"], family=r.get("Family")
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["product_id"],
            set_={"name": stmt.excluded.name, "family": stmt.excluded.family},
        )
        db.execute(stmt)
    return len(records)


def pull_opportunities(sf: Salesforce, db: Session, since: datetime) -> int:
    since_iso = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    q = f"""
        SELECT Id, Name, OwnerId, AccountId, Type, StageName, ForecastCategoryName,
               Amount, CloseDate, IsClosed, IsWon, CreatedDate
        FROM Opportunity
        WHERE CreatedDate >= {since_iso} OR LastModifiedDate >= {since_iso}
    """
    records = sf.query_all(q)["records"]
    for r in records:
        deal_type = DEAL_TYPE_MAP.get(r.get("Type") or "")
        stmt = pg_insert(DimOpportunity).values(
            opportunity_id=r["Id"],
            name=r["Name"],
            owner_id=r["OwnerId"],
            account_id=r.get("AccountId"),
            deal_type=deal_type,
            stage_name=r["StageName"],
            forecast_category=r.get("ForecastCategoryName"),
            amount=Decimal(r["Amount"]) if r.get("Amount") else None,
            close_date=_parse_date(r.get("CloseDate")),
            is_closed=r["IsClosed"],
            is_won=r["IsWon"],
            created_date=_parse_dt(r["CreatedDate"]),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["opportunity_id"],
            set_={
                "stage_name": stmt.excluded.stage_name,
                "amount": stmt.excluded.amount,
                "close_date": stmt.excluded.close_date,
                "is_closed": stmt.excluded.is_closed,
                "is_won": stmt.excluded.is_won,
                "deal_type": stmt.excluded.deal_type,
                "forecast_category": stmt.excluded.forecast_category,
            },
        )
        db.execute(stmt)
    return len(records)


def pull_line_items(sf: Salesforce, db: Session) -> int:
    q = """
        SELECT Id, OpportunityId, PricebookEntry.Product2Id, Quantity, TotalPrice
        FROM OpportunityLineItem
    """
    records = sf.query_all(q)["records"]
    for r in records:
        pbe = r.get("PricebookEntry") or {}
        product_id = pbe.get("Product2Id")
        if not product_id:
            continue
        stmt = pg_insert(OpportunityLineItem).values(
            line_item_id=r["Id"],
            opportunity_id=r["OpportunityId"],
            product_id=product_id,
            quantity=Decimal(str(r.get("Quantity") or 1)),
            total_price=Decimal(str(r.get("TotalPrice") or 0)),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["line_item_id"],
            set_={"quantity": stmt.excluded.quantity, "total_price": stmt.excluded.total_price},
        )
        db.execute(stmt)
    return len(records)


def pull_activities(sf: Salesforce, db: Session, since: datetime) -> int:
    """Pull Tasks and Events, normalize into FactActivity.

    TODO: Einstein Activity Capture data lives outside Task/Event. If your org uses
    EAC, plug in the EAC bulk export here as a third source. See CLAUDE.md.
    """
    since_iso = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    task_q = f"""
        SELECT Id, OwnerId, WhoId, WhatId, Subject, TaskSubtype, Type,
               ActivityDate, CallDurationInSeconds, CreatedDate
        FROM Task
        WHERE ActivityDate >= {since_iso[:10]} AND IsClosed = TRUE
    """
    task_records = sf.query_all(task_q)["records"]
    for r in task_records:
        category = _normalize_task_category(r.get("TaskSubtype"), r.get("Type"))
        stmt = pg_insert(FactActivity).values(
            activity_id=r["Id"],
            source_object="Task",
            owner_id=r["OwnerId"],
            who_id=r.get("WhoId"),
            what_id=r.get("WhatId"),
            activity_category=category,
            subject=r.get("Subject"),
            activity_date=_parse_date(r["ActivityDate"]),
            duration_seconds=r.get("CallDurationInSeconds"),
            created_date=_parse_dt(r["CreatedDate"]),
        )
        stmt = stmt.on_conflict_do_nothing(index_elements=["activity_id"])
        db.execute(stmt)

    event_q = f"""
        SELECT Id, OwnerId, WhoId, WhatId, Subject, ActivityDate,
               DurationInMinutes, CreatedDate
        FROM Event
        WHERE ActivityDate >= {since_iso[:10]}
    """
    event_records = sf.query_all(event_q)["records"]
    for r in event_records:
        duration_min = r.get("DurationInMinutes")
        stmt = pg_insert(FactActivity).values(
            activity_id=r["Id"],
            source_object="Event",
            owner_id=r["OwnerId"],
            who_id=r.get("WhoId"),
            what_id=r.get("WhatId"),
            activity_category="Meeting",
            subject=r.get("Subject"),
            activity_date=_parse_date(r["ActivityDate"]),
            duration_seconds=duration_min * 60 if duration_min else None,
            created_date=_parse_dt(r["CreatedDate"]),
        )
        stmt = stmt.on_conflict_do_nothing(index_elements=["activity_id"])
        db.execute(stmt)

    return len(task_records) + len(event_records)


def _normalize_task_category(subtype: str | None, type_field: str | None) -> str:
    s = (subtype or "").lower()
    t = (type_field or "").lower()
    if "call" in s or "call" in t:
        return "Call"
    if "email" in s or "email" in t:
        return "Email"
    return "Task"


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def _parse_date(value: str | None):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()


def _parse_since(s: str) -> datetime:
    if s.endswith("d") and s[:-1].isdigit():
        return datetime.utcnow() - timedelta(days=int(s[:-1]))
    return datetime.fromisoformat(s)


def run(since: str) -> None:
    since_dt = _parse_since(since)
    sf = _connect()

    with SessionLocal() as db:
        run_record = IngestionRun(
            source="salesforce", object_name="all", started_at=datetime.utcnow(), status="running"
        )
        db.add(run_record)
        db.flush()

        total = 0
        try:
            total += pull_users(sf, db)
            total += pull_accounts(sf, db)
            total += pull_products(sf, db)
            total += pull_opportunities(sf, db, since_dt)
            total += pull_line_items(sf, db)
            total += pull_activities(sf, db, since_dt)
            run_record.records_processed = total
            run_record.status = "success"
            run_record.completed_at = datetime.utcnow()
            db.commit()
            logger.info("Salesforce pull complete: %s records", total)
        except Exception as e:
            run_record.status = "failed"
            run_record.error_message = str(e)
            run_record.completed_at = datetime.utcnow()
            db.commit()
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--since", default="90d", help="e.g. '90d' or '2025-01-01'")
    args = parser.parse_args()
    logging.basicConfig(level="INFO")
    run(args.since)
