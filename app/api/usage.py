from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_api_key
from app.db.database import get_db
from app.models import Organization
from app.services.usage import get_monthly_usage

router = APIRouter(tags=["Usage"])


@router.get("/usage")
def get_customer_usage(
    api_key: dict = Depends(get_current_api_key),
    db: Session = Depends(get_db)
):
    organization = db.query(Organization).filter(
        Organization.id == api_key["organization_id"]
    ).first()

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found"
        )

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