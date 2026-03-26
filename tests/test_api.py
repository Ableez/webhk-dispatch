import pytest
from fakeredis.aioredis import FakeRedis
from httpx import ASGITransport, AsyncClient

from app.api import app
from app.db import Attempt


@pytest.fixture
def cli(db, fakeArq):
    app.state.arq = fakeArq
    app.state.redis = FakeRedis()
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://t")


@pytest.mark.asyncio
async def test_addDest(cli):
    async with cli as c:
        r = await c.post("/destinations", json={"url": "https://ex.com/hook"})
    assert r.status_code == 201
    assert r.json()["url"].startswith("https://ex.com")
    assert "id" in r.json()


@pytest.mark.asyncio
async def test_addDestBadUrl(cli):
    async with cli as c:
        r = await c.post("/destinations", json={"url": "not a url"})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_ingestQueuesJob(cli, db, fakeArq):
    async with cli as c:
        r = await c.post("/destinations", json={"url": "https://ex.com"})
        destId = r.json()["id"]
        r = await c.post("/webhooks/ingest", json={"destId": destId, "payload": {"a": 1}})
    assert r.status_code == 202
    body = r.json()
    assert "reqId" in body and "attemptId" in body

    assert len(fakeArq.jobs) == 1
    fn, args, _ = fakeArq.jobs[0]
    assert fn == "deliver"
    assert args[0] == body["attemptId"]
    assert args[3] == body["reqId"]

    async with db() as s:
        a = await s.get(Attempt, body["attemptId"])
        assert a.status == "pending"
        assert a.payload == {"a": 1}


@pytest.mark.asyncio
async def test_ingestUnknownDest(cli):
    async with cli as c:
        r = await c.post("/webhooks/ingest", json={"destId": "nope", "payload": {}})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_ingestRateLimited(cli, db):
    async with cli as c:
        r = await c.post("/destinations", json={"url": "https://ex.com"})
        destId = r.json()["id"]
        codes = []
        for _ in range(15):
            r = await c.post("/webhooks/ingest", json={"destId": destId, "payload": {}})
            codes.append(r.status_code)
    assert 429 in codes
