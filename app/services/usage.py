
import logging
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_api_key
from app.db.database import get_db
from app.models import Organization, UsageRecord


logger = logging.getLogger("uvicorn.error")


def record_usage(
    db: Session,
    organization_id: int,
    api_key_id: int
):
    usage = UsageRecord(
        organization_id=organization_id,
        api_key_id=api_key_id
    )

    db.add(usage)
    db.commit()

    return usage


def get_monthly_usage(db: Session, organization):
    now = datetime.now(timezone.utc)

    period_start = organization.billing_period_start
    period_end = period_start + timedelta(days=30)

    while now >= period_end:
        period_start = period_end
        period_end = period_start + timedelta(days=30)

    if period_start != organization.billing_period_start:
        organization.billing_period_start = period_start
        db.commit()

    total_usage = db.query(
        func.count(UsageRecord.id)
    ).filter(
        UsageRecord.organization_id == organization.id,
        UsageRecord.created_at >= period_start,
        UsageRecord.created_at < period_end
    ).scalar()

    return total_usage


def check_and_record_monthly_usage(
    db: Session,
    organization_id: int,
    api_key_id: int,
    monthly_limit: int
):
    total_start = time.perf_counter()

    lock_query_ms = 0
    count_query_ms = 0
    insert_ms = 0
    commit_ms = 0
    outcome = "error"

    try:
        # Measure organization query and row-lock acquisition
        stage_start = time.perf_counter()

        organization = db.query(Organization).filter(
            Organization.id == organization_id
        ).with_for_update().first()

        lock_query_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        if not organization:
            raise ValueError("Organization not found")

        now = datetime.now(timezone.utc)

        period_start = organization.billing_period_start
        period_end = period_start + timedelta(days=30)

        while now >= period_end:
            period_start = period_end
            period_end = period_start + timedelta(days=30)

        if period_start != organization.billing_period_start:
            organization.billing_period_start = period_start

        # Measure monthly usage COUNT query
        stage_start = time.perf_counter()

        total_usage = db.query(
            func.count(UsageRecord.id)
        ).filter(
            UsageRecord.organization_id == organization_id,
            UsageRecord.created_at >= period_start,
            UsageRecord.created_at < period_end
        ).scalar()

        count_query_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        # Check monthly allowance
        if total_usage >= monthly_limit:
            stage_start = time.perf_counter()

            db.commit()

            commit_ms = (
                time.perf_counter() - stage_start
            ) * 1000

            outcome = "denied"

            retry_after = max(
                1,
                int((period_end - now).total_seconds())
            )

            return {
                "allowed": False,
                "total_usage": total_usage,
                "retry_after": retry_after
            }

        # Measure insertion
        stage_start = time.perf_counter()

        usage = UsageRecord(
            organization_id=organization_id,
            api_key_id=api_key_id
        )

        db.add(usage)

        insert_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        # Measure database commit
        stage_start = time.perf_counter()

        db.commit()

        commit_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        outcome = "allowed"

        return {
            "allowed": True,
            "total_usage": total_usage + 1,
            "retry_after": 0
        }

    except Exception:
        db.rollback()
        raise

    finally:
        total_ms = (
            time.perf_counter() - total_start
        ) * 1000

        logger.info(
            "monthly_usage_timing "
            "organization_id=%s "
            "outcome=%s "
            "lock_query_ms=%.3f "
            "count_query_ms=%.3f "
            "insert_ms=%.3f "
            "commit_ms=%.3f "
            "total_ms=%.3f",
            organization_id,
            outcome,
            lock_query_ms,
            count_query_ms,
            insert_ms,
            commit_ms,
            total_ms
        )
