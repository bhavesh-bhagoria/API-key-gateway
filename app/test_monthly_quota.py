from app.db.database import SessionLocal
from app.services.usage import check_and_record_monthly_usage


db = SessionLocal()

try:
    result = check_and_record_monthly_usage(
        db=db,
        organization_id=1,
        api_key_id=4,
        monthly_limit=2
    )

    print("Allowed:", result["allowed"])
    print("Current usage:", result["total_usage"])
    print("Retry after:", result["retry_after"], "seconds")

finally:
    db.close()