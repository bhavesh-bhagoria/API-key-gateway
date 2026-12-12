from app.models import Organization, SubscriptionPlan


def create_organization(db, name, plan_id):

    plan = db.query(SubscriptionPlan).filter(
        SubscriptionPlan.id == plan_id
    ).first()

    if not plan:
        return None

    try:
        organization = Organization(
            name=name,
            plan_id=plan_id
        )

        db.add(organization)
        db.commit()
        db.refresh(organization)

        return organization

    except Exception:
        db.rollback()
        raise

def change_organization_plan(db, organization_id, plan_id):
    organization = db.query(Organization).filter(
        Organization.id == organization_id
    ).first()

    if not organization:
        return None

    plan = db.query(SubscriptionPlan).filter(
        SubscriptionPlan.id == plan_id
    ).first()

    if not plan:
        return None

    try:
        organization.plan_id = plan_id

        db.commit()
        db.refresh(organization)

        return organization

    except Exception:
        db.rollback()
        raise