from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.auth import authenticate_api_key

api_key_header = APIKeyHeader(
    name="X-API-Key",
    scheme_name="CustomerAPIKey",
    auto_error=False
)


def get_current_api_key(
    api_key: str = Depends(api_key_header),
    db: Session = Depends(get_db)
):
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="API key missing"
        )

    api_key_record = authenticate_api_key(
        db=db,
        raw_key=api_key
    )

    if not api_key_record:
        raise HTTPException(
            status_code=401,
            detail="Invalid or inactive API key"
        )

    return api_key_record