from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse
)
from app.services.organization import create_organization

router = APIRouter(
    prefix="/admin/organizations",
    tags=["Organizations"]
)


@router.post("/", response_model=OrganizationResponse)
def create_new_organization(
    data: OrganizationCreate,
    db: Session = Depends(get_db)
):
    try:
        organization = create_organization(
            db=db,
            name=data.name,
            plan_id=data.plan_id
        )

        if not organization:
            raise HTTPException(
                status_code=404,
                detail="Subscription plan not found"
            )

        return organization

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=409,
            detail="Could not create organization. Name may already exist."
        )