
import asyncio
import uuid

import pytest

from app.core.redis import redis_client
from app.services.rate_limiter import check_rate_limit


@pytest.mark.asyncio
async def test_rate_limit_allows_only_five_concurrent_requests():
    # Use a unique organization ID to avoid conflicts with other tests.
    organization_id = uuid.uuid4().int % 1_000_000_000

    redis_key = f"gateway:rate_limit:org:{organization_id}"

    # Start with a clean Redis key.
    await redis_client.delete(redis_key)

    try:
        # Send 10 requests simultaneously.
        tasks = [
            check_rate_limit(
                organization_id=organization_id,
                limit=5
            )
            for _ in range(10)
        ]

        results = await asyncio.gather(*tasks)

        allowed = sum(
            1 for result in results if result["allowed"]
        )

        rejected = sum(
            1 for result in results if not result["allowed"]
        )

        # Verify the rate limiter enforces the limit atomically.
        assert allowed == 5
        assert rejected == 5

    finally:
        # Clean up after the test.
        await redis_client.delete(redis_key)
