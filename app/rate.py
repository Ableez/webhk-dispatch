import time

from redis.asyncio import Redis

from app.cfg import cfg


async def checkRate(r: Redis) -> bool:
    """fixed window counter, true if under limit"""
    bucket = int(time.time()) // cfg.rateWindowSec
    key = f"whk:rl:{bucket}"
    n = await r.incr(key)
    if n == 1:
        await r.expire(key, cfg.rateWindowSec + 1)
    return n <= cfg.rateLimit
