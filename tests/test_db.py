import pytest

from app.db import Attempt, DeadLetter, Destination


@pytest.mark.asyncio
async def test_destDefaults(db):
    async with db() as s:
        d = Destination(url="https://x.com/hook")
        s.add(d)
        await s.commit()
        assert d.id and len(d.id) == 36
        assert d.active is True
        assert d.createdAt


@pytest.mark.asyncio
async def test_attemptLinksDest(db):
    async with db() as s:
        d = Destination(url="https://x.com")
        s.add(d)
        await s.flush()
        a = Attempt(destId=d.id, payload={"k": 1})
        s.add(a)
        await s.commit()
        assert a.status == "pending"
        assert a.retries == 0
        assert a.httpCode is None


@pytest.mark.asyncio
async def test_deadLetter(db):
    async with db() as s:
        dl = DeadLetter(payload={"x": 1}, url="https://y.com", err="boom")
        s.add(dl)
        await s.commit()
        assert dl.abandonedAt
