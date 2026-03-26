import uuid
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, HttpUrl
from redis.asyncio import Redis
from sqlalchemy import select

from app.cfg import cfg
from app.db import Attempt, Destination, getSesh, initDb
from app.log import bindReq, getLog, setupLog
from app.rate import checkRate


class NewDest(BaseModel):
    url: HttpUrl


class IngestReq(BaseModel):
    destId: str
    payload: dict


@asynccontextmanager
async def lifespan(app: FastAPI):
    setupLog()
    await initDb()
    app.state.arq = await create_pool(RedisSettings.from_dsn(cfg.redisUrl))
    app.state.redis = Redis.from_url(cfg.redisUrl)
    getLog().info("up")
    yield
    await app.state.arq.close()
    await app.state.redis.aclose()
    getLog().info("down")


app = FastAPI(title="webhk-dispatch", lifespan=lifespan)


async def rateGuard():
    ok = await checkRate(app.state.redis)
    if not ok:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "slow down")


@app.post("/destinations", status_code=status.HTTP_201_CREATED)
async def addDest(body: NewDest):
    """register a new target url"""
    async with getSesh() as s:
        d = Destination(url=str(body.url))
        s.add(d)
        await s.commit()
        getLog().info("dest added", destId=d.id, url=d.url)
        return {"id": d.id, "url": d.url}


@app.post("/webhooks/ingest", status_code=status.HTTP_202_ACCEPTED,
          dependencies=[Depends(rateGuard)])
async def ingest(body: IngestReq):
    """take payload, queue it, return fast"""
    reqId = str(uuid.uuid4())
    bindReq(reqId)
    log = getLog()

    async with getSesh() as s:
        d = await s.get(Destination, body.destId)
        if not d or not d.active:
            log.warning("bad dest", destId=body.destId)
            raise HTTPException(status.HTTP_404_NOT_FOUND, "dest not found or inactive")

        att = Attempt(destId=d.id, payload=body.payload)
        s.add(att)
        await s.commit()

        await app.state.arq.enqueue_job(
            "deliver", att.id, d.url, body.payload, reqId
        )
        log.info("queued", attemptId=att.id, destId=d.id)
        return {"reqId": reqId, "attemptId": att.id}


@app.get("/destinations")
async def listDests():
    async with getSesh() as s:
        rows = (await s.execute(select(Destination).where(Destination.active))).scalars().all()
        return [{"id": d.id, "url": d.url} for d in rows]
