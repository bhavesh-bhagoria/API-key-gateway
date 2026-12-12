import asyncio
from app.core.redis import redis_client


async def test_redis():
    response = await redis_client.ping()
    print("Redis connected:", response)

    await redis_client.aclose()


asyncio.run(test_redis())