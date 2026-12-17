from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Organization

from app.models import UsageRecord
from app.models import UsageRecord
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.security import get_current_api_key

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

    # Move forward if the current 30-day period has expired
    while now >= period_end:
        period_start = period_end
        period_end = period_start + timedelta(days=30)

    # Save the new billing period start date
    if period_start != organization.billing_period_start:
        organization.billing_period_start = period_start
        db.commit()

    # Count requests made during the current billing period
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
    try:
        # Lock the organization row
        organization = db.query(Organization).filter(
            Organization.id == organization_id
        ).with_for_update().first()

        if not organization:
            raise ValueError("Organization not found")

        now = datetime.now(timezone.utc)

        period_start = organization.billing_period_start
        period_end = period_start + timedelta(days=30)

        # Move to the current 30-day period
        while now >= period_end:
            period_start = period_end
            period_end = period_start + timedelta(days=30)

        if period_start != organization.billing_period_start:
            organization.billing_period_start = period_start

        # Count requests in the current billing period
        total_usage = db.query(
            func.count(UsageRecord.id)
        ).filter(
            UsageRecord.organization_id == organization_id,
            UsageRecord.created_at >= period_start,
            UsageRecord.created_at < period_end
        ).scalar()

        # Check monthly allowance
        if total_usage >= monthly_limit:
            db.commit()

            retry_after = max(
                1,
                int((period_end - now).total_seconds())
            )

            return {
                "allowed": False,
                "total_usage": total_usage,
                "retry_after": retry_after
            }

        # Record this request
        usage = UsageRecord(
            organization_id=organization_id,
            api_key_id=api_key_id
        )

        db.add(usage)
        db.commit()

        return {
            "allowed": True,
            "total_usage": total_usage + 1,
            "retry_after": 0
        }

    except Exception:
        db.rollback()
        raise