from app.db.database import SessionLocal
from app.models import Organization
from app.services.usage import get_monthly_usage


db = SessionLocal()

try:
    organization = db.query(Organization).filter(
        Organization.id == 1
    ).first()

    if not organization:
        print("Organization not found")
    else:
        total_usage = get_monthly_usage(
            db=db,
            organization=organization
        )

        print("Organization ID:", organization.id)
        print("Monthly usage:", total_usage)

finally:
    db.close()