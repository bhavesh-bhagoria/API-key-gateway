
import logging
import time
from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy.orm import Session

from app.models import Organization, UsageRecord

logger = logging.getLogger("uvicorn.error")


def advance_billing_period(
    organization: Organization,
    now: datetime
) -> None:
    """
    Check whether the organization's 30-day billing period has expired.

    If expired, advance the billing period and reset monthly usage.
    The caller must hold a database lock on the organization.
    """

    period_start: datetime = cast(
        datetime,
        organization.billing_period_start
    )

    period_end = period_start + timedelta(days=30)

    # Advance through any expired billing periods.
    while now >= period_end:
        period_start = period_end
        period_end = period_start + timedelta(days=30)

    # Reset the counter only when a new billing period begins.
    if period_start != organization.billing_period_start:
        setattr(organization, "billing_period_start", period_start)  # noqa: B010
        setattr(organization, "monthly_used_requests", 0)  # noqa: B010


def record_usage(
    db: Session,
    organization_id: int,
    api_key_id: int
):
    """
    Record a usage entry independently.

    The monthly quota-checking function below performs its own
    counter update and usage insertion in one transaction.
    """

    usage = UsageRecord(
        organization_id=organization_id,
        api_key_id=api_key_id
    )

    db.add(usage)
    db.commit()

    return usage


def get_monthly_usage(
    db: Session,
    organization: Organization
) -> int:
    """
    Return the organization's current monthly usage counter.

    Lock the organization so a billing-period reset cannot race
    with another request updating its usage.
    """

    locked_organization = db.query(Organization).filter(
        Organization.id == organization.id
    ).with_for_update().populate_existing().first()

    if not locked_organization:
        return 0

    advance_billing_period(
        locked_organization,
        datetime.now(UTC)
    )

    # Read the stored counter instead of running COUNT(*).
    total_usage = cast(
        int,
        locked_organization.monthly_used_requests or 0
    )

    db.commit()

    return total_usage


def check_and_record_monthly_usage(
    db: Session,
    organization_id: int,
    api_key_id: int,
    monthly_limit: int
):
    """
    Atomically check monthly quota and record an accepted request.

    The organization row lock protects concurrent requests from
    exceeding the monthly allowance.

    The counter update and usage-record insertion happen in the
    same transaction. If either fails, the transaction is rolled back.
    """

    total_start = time.perf_counter()

    lock_query_ms = 0.0
    counter_read_ms = 0.0
    insert_ms = 0.0
    commit_ms = 0.0
    outcome = "error"

    try:
        # Acquire the organization row lock.
        stage_start = time.perf_counter()

        organization = db.query(Organization).filter(
            Organization.id == organization_id
        ).with_for_update().first()

        lock_query_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        if not organization:
            raise ValueError("Organization not found")

        # Handle billing-period expiration before checking quota.
        advance_billing_period(
            organization,
            datetime.now(UTC)
        )

        # Read the stored counter instead of executing COUNT(*).
        stage_start = time.perf_counter()

        total_usage = cast(
            int,
            organization.monthly_used_requests or 0
        )

        counter_read_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        # Reject the request if the monthly allowance is exhausted.
        if total_usage >= monthly_limit:
            period_start: datetime = cast(
                datetime,
                organization.billing_period_start
            )

            retry_after = max(
                1,
                int((
                    period_start
                    + timedelta(days=30)
                    - datetime.now(UTC)
                ).total_seconds())
            )

            stage_start = time.perf_counter()

            # Commit any billing-period reset, if one occurred.
            db.commit()

            commit_ms = (
                time.perf_counter() - stage_start
            ) * 1000

            outcome = "denied"

            return {
                "allowed": False,
                "total_usage": total_usage,
                "retry_after": retry_after
            }

        # Increment the monthly counter.
        # The organization lock prevents concurrent quota overshooting.
        stage_start = time.perf_counter()

        setattr(organization,"monthly_used_requests",total_usage + 1)  # noqa: B010

        # Create the corresponding usage record.
        usage = UsageRecord(
            organization_id=organization_id,
            api_key_id=api_key_id
        )

        db.add(usage)

        insert_ms = (
            time.perf_counter() - stage_start
        ) * 1000

        # Commit both the counter update and usage record together.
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
        # Roll back both changes if anything fails.
        db.rollback()
        raise

    finally:
        # Measure the complete monthly quota operation.
        total_ms = (
            time.perf_counter() - total_start
        ) * 1000

        logger.info(
            "monthly_usage_timing "
            "organization_id=%s "
            "outcome=%s "
            "lock_query_ms=%.3f "
            "counter_read_ms=%.3f "
            "insert_ms=%.3f "
            "commit_ms=%.3f "
            "total_ms=%.3f",
            organization_id,
            outcome,
            lock_query_ms,
            counter_read_ms,
            insert_ms,
            commit_ms,
            total_ms
        )
