import time

from packages.core.exceptions import RateLimitError
from packages.core.redis_client import get_redis


async def check_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    redis = await get_redis()
    now = int(time.time())
    window_key = f"rl:{key}:{now // window_seconds}"
    count = await redis.incr(window_key)
    if count == 1:
        await redis.expire(window_key, window_seconds)
    if count > limit:
        raise RateLimitError(f"Rate limit exceeded: {limit} per {window_seconds}s")


async def check_api_rate_limit(user_id: str) -> None:
    from packages.core.config import settings

    await check_rate_limit(
        f"api:{user_id}",
        settings.rate_limit_requests_per_minute,
        60,
    )


async def check_research_rate_limit(org_id: str) -> None:
    from packages.core.config import settings

    await check_rate_limit(
        f"research:{org_id}",
        settings.rate_limit_research_per_hour,
        3600,
    )
