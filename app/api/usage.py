from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.security import get_current_api_key
from app.services.usage import get_monthly_usage
from app.models import APIKey


router = APIRouter(
    tags=["Usage"]
)


@router.get("/usage")
def get_customer_usage(
    api_key: APIKey = Depends(get_current_api_key),
    db: Session = Depends(get_db)
):
    organization = api_key.organization

    total_usage = get_monthly_usage(
        db=db,
        organization=organization
    )

    monthly_limit = organization.plan.monthly_request_limit

    remaining_requests = max(
        0,
        monthly_limit - total_usage
    )

    return {
        "organization_id": organization.id,
        "plan": organization.plan.name,
        "monthly_limit": monthly_limit,
        "used_requests": total_usage,
        "remaining_requests": remaining_requests
    }