from fastapi import APIRouter, Depends, HTTPException, status
from starlette.concurrency import run_in_threadpool

from app.core.security import get_current_api_key
from app.db.database import SessionLocal
from app.services.rate_limiter import RateLimitStoreUnavailable, check_rate_limit
from app.services.usage import check_and_record_monthly_usage

router = APIRouter(
    prefix="/v1",
    tags=["Quotes"]
)


def check_monthly_usage(
    organization_id: int,
    api_key_id: int,
    monthly_limit: int
):
    db = SessionLocal()

    try:
        return check_and_record_monthly_usage(
            db=db,
            organization_id=organization_id,
            api_key_id=api_key_id,
            monthly_limit=monthly_limit
        )
    finally:
        db.close()


@router.get("/quote")
async def get_quote(
    api_key: dict = Depends(get_current_api_key)
):
    organization_id = api_key["organization_id"]

    # 1. Check short-term rate limit
    try:
        result = await check_rate_limit(
            organization_id=organization_id,
            limit=api_key["requests_per_minute"]
        )

    except RateLimitStoreUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limiting service is temporarily unavailable."
        )

    if not result["allowed"]:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(result["remaining_time"])
            }
        )

    # 2. Check monthly usage in a worker thread
    usage_result = await run_in_threadpool(
        check_monthly_usage,
        organization_id,
        api_key["id"],
        api_key["monthly_request_limit"]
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
