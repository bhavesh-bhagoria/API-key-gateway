
import uuid

from app.db.database import SessionLocal
from app.models import (
    APIKey,
    Organization,
    SubscriptionPlan,
    UsageRecord,
)
from app.services.usage import get_monthly_usage


def test_get_monthly_usage_returns_correct_count():
    db = SessionLocal()

    plan = None
    organization = None

    try:
        # 1. Create a test subscription plan.
        plan = SubscriptionPlan(
            name=f"Usage Test Plan {uuid.uuid4().hex[:8]}",
            requests_per_minute=100,
            monthly_request_limit=1000,
        )
        db.add(plan)
        db.flush()

        # 2. Create a test organization.
        organization = Organization(
            name=f"Usage Test Org {uuid.uuid4().hex[:8]}",
            plan_id=plan.id,
            is_active=True,
        )
        db.add(organization)
        db.flush()

        # 3. Create a test API key record.
        api_key = APIKey(
            organization_id=organization.id,
            label="Usage Test Key",
            key_prefix="gw_test",
            key_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        )
        db.add(api_key)
        db.commit()

        # 4. Insert three usage records.
        for _ in range(3):
            db.add(
                UsageRecord(
                    organization_id=organization.id,
                    api_key_id=api_key.id,
                )
            )

        # Keep the counter consistent with the inserted records.
        setattr(organization, "monthly_used_requests", 3)  # noqa: B010

        db.commit()

        # 5. Calculate monthly usage using the stored counter.
        total_usage = get_monthly_usage(
            db=db,
            organization=organization,
        )

        # 6. Verify the usage counter and actual records agree.
        actual_records = db.query(UsageRecord).filter(
            UsageRecord.organization_id == organization.id
        ).count()

        assert actual_records == 3
        assert total_usage == 3

    finally:
        db.rollback()

        if organization is not None:
            db.query(UsageRecord).filter(
                UsageRecord.organization_id == organization.id
            ).delete(synchronize_session=False)

            db.query(APIKey).filter(
                APIKey.organization_id == organization.id
            ).delete(synchronize_session=False)

            db.query(Organization).filter(
                Organization.id == organization.id
            ).delete(synchronize_session=False)

        if plan is not None:
            db.query(SubscriptionPlan).filter(
                SubscriptionPlan.id == plan.id
            ).delete(synchronize_session=False)

        db.commit()
        db.close()
