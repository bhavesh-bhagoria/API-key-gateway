
import uuid

from app.db.database import SessionLocal
from app.models import APIKey, Organization, SubscriptionPlan, UsageRecord
from app.services.usage import check_and_record_monthly_usage


def test_monthly_quota_allows_two_requests_and_rejects_third():
    db = SessionLocal()

    organization = None
    plan = None

    try:
        # 1. Create a dedicated test plan.
        plan = SubscriptionPlan(
            name=f"Test Plan {uuid.uuid4().hex[:8]}",
            requests_per_minute=100,
            monthly_request_limit=2
        )
        db.add(plan)
        db.flush()

        # 2. Create a test organization.
        organization = Organization(
            name=f"Test Org {uuid.uuid4().hex[:8]}",
            plan_id=plan.id,
            is_active=True
        )
        db.add(organization)
        db.flush()

        # 3. Create a test API key record.
        api_key = APIKey(
            organization_id=organization.id,
            label="Monthly Quota Test",
            key_prefix="gw_test",
            key_hash=uuid.uuid4().hex + uuid.uuid4().hex
        )
        db.add(api_key)
        db.commit()

        # 4. First request should be allowed.
        first = check_and_record_monthly_usage(
            db=db,
            organization_id=organization.id,
            api_key_id=api_key.id,
            monthly_limit=2
        )

        # 5. Second request should be allowed.
        second = check_and_record_monthly_usage(
            db=db,
            organization_id=organization.id,
            api_key_id=api_key.id,
            monthly_limit=2
        )

        # 6. Third request should be rejected.
        third = check_and_record_monthly_usage(
            db=db,
            organization_id=organization.id,
            api_key_id=api_key.id,
            monthly_limit=2
        )

        # 7. Verify the results.
        assert first["allowed"] is True
        assert first["total_usage"] == 1

        assert second["allowed"] is True
        assert second["total_usage"] == 2

        assert third["allowed"] is False
        assert third["total_usage"] == 2
        assert third["retry_after"] > 0

    finally:
        # 8. Clean up test records in foreign-key order.
        if organization is not None:
            db.rollback()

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
