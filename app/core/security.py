
from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader

from app.db.database import SessionLocal
from app.services.auth import authenticate_api_key

api_key_header = APIKeyHeader(
    name="X-API-Key",
    scheme_name="CustomerAPIKey",
    auto_error=False
)


def get_current_api_key(
    api_key: str = Depends(api_key_header)
):
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="API key missing"
        )

    # Create a separate session for authentication.
    db = SessionLocal()

    try:
        api_key_record = authenticate_api_key(
            db=db,
            raw_key=api_key
        )

        if not api_key_record:
            raise HTTPException(
                status_code=401,
                detail="Invalid or inactive API key"
            )

        # Copy required values before closing the session.
        result = {
            "id": api_key_record.id,
            "organization_id": api_key_record.organization_id,
            "requests_per_minute": (
                api_key_record.organization.plan.requests_per_minute
            ),
            "monthly_request_limit": (
                api_key_record.organization.plan.monthly_request_limit
            )
        }

        return result

    finally:
        db.close()
