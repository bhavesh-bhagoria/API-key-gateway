from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.admin_security import verify_admin
from app.db.database import get_db
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse,
    PlanUpdate,
)
from app.services.organization import change_organization_plan, create_organization

router = APIRouter(
    prefix="/admin/organizations",
    tags=["Organizations"],
    dependencies=[Depends(verify_admin)]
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

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not create organization. Name may already exist."
        )

@router.put("/{organization_id}/plan", response_model=OrganizationResponse)
def update_organization_plan(
    organization_id: int,
    data: PlanUpdate,
    db: Session = Depends(get_db)
):
    organization = change_organization_plan(
        db=db,
        organization_id=organization_id,
        plan_id=data.plan_id
    )

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization or subscription plan not found"
        )

    return organization