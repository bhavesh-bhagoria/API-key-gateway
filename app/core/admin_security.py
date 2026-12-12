import secrets

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader

from app.core.config import settings


admin_key_header = APIKeyHeader(
    name="X-Admin-Key",
    scheme_name="AdminAPIKey",
    auto_error=False
)


def verify_admin(
    admin_key: str = Depends(admin_key_header)
):
    if not admin_key:
        raise HTTPException(
            status_code=401,
            detail="Admin key missing"
        )

    if not secrets.compare_digest(
        admin_key,
        settings.ADMIN_API_KEY
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid admin key"
        )

    return True