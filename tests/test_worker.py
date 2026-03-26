import httpx
import pytest
from sqlalchemy import select

import app.worker as wrk
from app.cfg import cfg
from app.db import Attempt, DeadLetter, Destination
from app.worker import calcBackoff, deliver

realCli = httpx.AsyncClient


def test_backoffGrows():
    assert calcBackoff(1) == 2 * cfg.baseDelaySec
    assert calcBackoff(2) == 4 * cfg.baseDelaySec
    assert calcBackoff(3) == 8 * cfg.baseDelaySec
    assert calcBackoff(5) == 32 * cfg.baseDelaySec


async def mkAttempt(db, retries=0):
    async with db() as s:
        d = Destination(url="https://ex.com")
        s.add(d)
        await s.flush()
        a = Attempt(destId=d.id, payload={"x": 1}, retries=retries)
        s.add(a)
        await s.commit()
        return a.id, d.url


def mockCli(code=200, raiseErr=None):
    def handler(req):
        if raiseErr:
            raise raiseErr
        return httpx.Response(code)
    return realCli(transport=httpx.MockTransport(handler))


def patchHttp(mp, **kw):
    mp.setattr(wrk.httpx, "AsyncClient", lambda **_: mockCli(**kw))


@pytest.mark.asyncio
async def test_deliverOk(db, fakeArq, monkeypatch):
    attId, url = await mkAttempt(db)
    patchHttp(monkeypatch, code=200)

    await deliver({"redis": fakeArq}, attId, url, {"x": 1}, "req1")

    async with db() as s:
        a = await s.get(Attempt, attId)
        assert a.status == "ok"
        assert a.httpCode == 200
    assert len(fakeArq.jobs) == 0


@pytest.mark.asyncio
async def test_deliverFailRequeues(db, fakeArq, monkeypatch):
    attId, url = await mkAttempt(db)
    patchHttp(monkeypatch, code=500)

    await deliver({"redis": fakeArq}, attId, url, {"x": 1}, "req1")

    async with db() as s:
        a = await s.get(Attempt, attId)
        assert a.retries == 1
        assert a.status == "pending"
    assert len(fakeArq.jobs) == 1
    _, args, kw = fakeArq.jobs[0]
    assert args[0] == attId
    assert kw["_defer_by"] == calcBackoff(1)


@pytest.mark.asyncio
async def test_deliverTimeoutRequeues(db, fakeArq, monkeypatch):
    attId, url = await mkAttempt(db)
    patchHttp(monkeypatch, raiseErr=httpx.ConnectTimeout("timeout"))

    await deliver({"redis": fakeArq}, attId, url, {"x": 1}, "req1")

    async with db() as s:
        a = await s.get(Attempt, attId)
        assert a.retries == 1
    assert len(fakeArq.jobs) == 1


@pytest.mark.asyncio
async def test_deliverDeadLetters(db, fakeArq, monkeypatch):
    attId, url = await mkAttempt(db, retries=cfg.maxRetries)
    patchHttp(monkeypatch, code=503)

    await deliver({"redis": fakeArq}, attId, url, {"x": 1}, "req1")

    async with db() as s:
        a = await s.get(Attempt, attId)
        assert a.status == "fail"
        dls = (await s.execute(select(DeadLetter))).scalars().all()
        assert len(dls) == 1
        assert dls[0].url == url
        assert "503" in dls[0].err
    assert len(fakeArq.jobs) == 0
