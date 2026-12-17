from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.admin_security import verify_admin
from app.db.database import get_db
from app.schemas.api_key import APIKeyCreate, APIKeyCreated
from app.services.api_key import (
    generate_api_key,
    rotate_api_key,
    revoke_api_key
)

router = APIRouter(
    prefix="/admin/api-keys",
    tags=["API Keys"],
    dependencies=[Depends(verify_admin)]
)


@router.post("/", response_model=APIKeyCreated)
def create_new_api_key(
    data: APIKeyCreate,
    db: Session = Depends(get_db)
):
    result = generate_api_key(
        db=db,
        organization_id=data.organization_id,
        label=data.label
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Organization not found or inactive"
        )

    api_key, raw_key = result

    return APIKeyCreated(
        id=api_key.id,
        organization_id=api_key.organization_id,
        label=api_key.label,
        key_prefix=api_key.key_prefix,
        is_active=api_key.is_active,
        api_key=raw_key
    )


@router.post("/{api_key_id}/rotate", response_model=APIKeyCreated)
def rotate_existing_api_key(
    api_key_id: int,
    db: Session = Depends(get_db)
):
    result = rotate_api_key(
        db=db,
        api_key_id=api_key_id
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="API key not found or inactive"
        )

    api_key, raw_key = result

    return APIKeyCreated(
        id=api_key.id,
        organization_id=api_key.organization_id,
        label=api_key.label,
        key_prefix=api_key.key_prefix,
        is_active=api_key.is_active,
        api_key=raw_key
    )

@router.post("/{api_key_id}/revoke")
def revoke_existing_api_key(
    api_key_id: int,
    db: Session = Depends(get_db)
):
    api_key = revoke_api_key(
        db=db,
        api_key_id=api_key_id
    )

    if not api_key:
        raise HTTPException(
            status_code=404,
            detail="API key not found or already inactive"
        )

    return {
        "message": "API key revoked successfully",
        "api_key_id": api_key.id,
        "revoked_at": api_key.revoked_at
    }
