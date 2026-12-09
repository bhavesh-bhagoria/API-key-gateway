
from app.db.database import SessionLocal
from app.models import SubscriptionPlan


plans = [
    {
        "name": "Basic",
        "requests_per_minute": 5,
        "monthly_request_limit": 1000,
    },
    {
        "name": "Pro",
        "requests_per_minute": 30,
        "monthly_request_limit": 10000,
    },
    {
        "name": "Enterprise",
        "requests_per_minute": 100,
        "monthly_request_limit": 100000,
    },
]


def seed_plans():
    db = SessionLocal()

    try:
        for plan_data in plans:
            existing_plan = (
                db.query(SubscriptionPlan)
                .filter(
                    SubscriptionPlan.name == plan_data["name"]
                )
                .first()
            )

            if existing_plan:
                print(f"{plan_data['name']} already exists")
                continue

            plan = SubscriptionPlan(**plan_data)
            db.add(plan)

        db.commit()
        print("Subscription plans created successfully")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_plans()
