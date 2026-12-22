
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_api_key
from app.db.database import get_db
from app.services.rate_limiter import check_rate_limit
from app.services.usage import check_and_record_monthly_usage


router = APIRouter(
    prefix="/v1",
    tags=["Quotes"]
)


@router.get("/quote")
async def get_quote(
    api_key: dict = Depends(get_current_api_key),
    db: Session = Depends(get_db)
):
    organization_id = api_key["organization_id"]

    # 1. Check short-term rate limit
    result = await check_rate_limit(
        organization_id=organization_id,
        limit=api_key["requests_per_minute"]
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
    usage_result = check_and_record_monthly_usage(
        db=db,
        organization_id=organization_id,
        api_key_id=api_key["id"],
        monthly_limit=api_key["monthly_request_limit"]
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
