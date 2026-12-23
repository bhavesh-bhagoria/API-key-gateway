import asyncio

from app.core.redis import redis_client


async def main():
    await redis_client.set("org:1:requests", 1)

    count = await redis_client.get("org:1:requests")
    print("Initial count:", count)

    await redis_client.incr("org:1:requests")

    count = await redis_client.get("org:1:requests")
    print("Updated count:", count)

    await redis_client.expire("org:1:requests", 60)

    ttl = await redis_client.ttl("org:1:requests")
    print("Remaining time:", ttl)

    await redis_client.aclose()


asyncio.run(main())