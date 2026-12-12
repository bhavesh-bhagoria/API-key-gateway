from fastapi import APIRouter, Depends, HTTPException
from fastapi import status
from sqlalchemy.orm import Session

from app.core.security import get_current_api_key
from app.db.database import get_db
from app.models import APIKey
from app.services.rate_limiter import check_rate_limit

from app.services.usage import check_and_record_monthly_usage



router = APIRouter(
    prefix="/v1",
    tags=["Quotes"]
)


@router.get("/quote")
async def get_quote(
    api_key: APIKey = Depends(get_current_api_key),
    db: Session = Depends(get_db)
):
    organization_id = api_key.organization_id

    # 1. Check short-term rate limit
    request_limit = (
        api_key.organization.plan.requests_per_minute
    )

    result = await check_rate_limit(
        organization_id=organization_id,
        limit=request_limit
    )

    if not result["allowed"]:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(result["remaining_time"])
            }
        )

    # 2. Check monthly request allowance
    monthly_limit = (
        api_key.organization.plan.monthly_request_limit
    )

    usage_result = check_and_record_monthly_usage(
        db=db,
        organization_id=organization_id,
        api_key_id=api_key.id,
        monthly_limit=monthly_limit
    )

    if not usage_result["allowed"]:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Monthly request limit exceeded.",
            headers={
                "Retry-After": str(usage_result["retry_after"])
            }
        )

    # 3. Return the quote
    return {
        "quote": "Success is the sum of small efforts repeated daily.",
        "organization_id": organization_id
    }