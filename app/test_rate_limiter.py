
import asyncio

from app.core.redis import redis_client
from app.services.rate_limiter import check_rate_limit


async def send_request(request_number):
    result = await check_rate_limit(
        organization_id=999999,
        limit=5
    )

    print(
        f"Request {request_number}: "
        f"{'Allowed' if result['allowed'] else 'Rejected'}"
    )

    return result


async def main():
    key = "gateway:rate_limit:org:999999"

    await redis_client.delete(key)

    tasks = [
        send_request(i)
        for i in range(1, 11)
    ]

    results = await asyncio.gather(*tasks)

    allowed = sum(1 for result in results if result["allowed"])
    rejected = sum(1 for result in results if not result["allowed"])

    print("\nFinal Results:")
    print("Allowed:", allowed)
    print("Rejected:", rejected)

    await redis_client.delete(key)
    await redis_client.aclose()


asyncio.run(main())
