
import logging

from redis.exceptions import RedisError

from app.core.redis import redis_client

logger = logging.getLogger("uvicorn.error")


class RateLimitStoreUnavailable(Exception):
    pass


RATE_LIMIT_SCRIPT = """
local current = tonumber(redis.call("GET", KEYS[1]) or "0")
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])

if current >= limit then
    local ttl = redis.call("TTL", KEYS[1])

    if ttl < 0 then
        redis.call("EXPIRE", KEYS[1], window)
        ttl = window
    end

    return {0, current, ttl}
end

local count = redis.call("INCR", KEYS[1])

local ttl = redis.call("TTL", KEYS[1])

if ttl < 0 then
    redis.call("EXPIRE", KEYS[1], window)
    ttl = window
end

return {1, count, ttl}
"""


rate_limit_script = redis_client.register_script(
    RATE_LIMIT_SCRIPT
)


async def check_rate_limit(
    organization_id: int,
    limit: int,
    window_seconds: int = 60
):
    if organization_id <= 0:
        raise ValueError("Invalid organization ID")

    if limit <= 0:
        raise ValueError("Rate limit must be greater than zero")

    if window_seconds <= 0:
        raise ValueError("Window must be greater than zero")

    redis_key = f"gateway:rate_limit:org:{organization_id}"

    try:
        result = await rate_limit_script(
            keys=[redis_key],
            args=[limit, window_seconds]
        )

    except (RedisError, TimeoutError) as exc:
        logger.exception("Redis rate limiter is unavailable")
        raise RateLimitStoreUnavailable from exc

    allowed = bool(result[0])
    current_count = int(result[1])
    remaining_time = int(result[2])

    return {
        "allowed": allowed,
        "current_count": current_count,
        "remaining_time": remaining_time
    }
