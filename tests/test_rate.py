import pytest
from fakeredis.aioredis import FakeRedis

from app.cfg import cfg
from app.rate import checkRate


@pytest.mark.asyncio
async def test_underLimit():
    r = FakeRedis()
    for _ in range(cfg.rateLimit):
        assert await checkRate(r) is True
    await r.aclose()


@pytest.mark.asyncio
async def test_overLimit():
    r = FakeRedis()
    for _ in range(cfg.rateLimit):
        await checkRate(r)
    assert await checkRate(r) is False
    await r.aclose()
