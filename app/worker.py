import httpx
from arq.connections import RedisSettings

from app.cfg import cfg
from app.db import Attempt, DeadLetter, getSesh
from app.log import bindReq, getLog, setupLog


def calcBackoff(retries: int) -> int:
    """2^n * base, in seconds"""
    return (2 ** retries) * cfg.baseDelaySec


async def deliver(ctx, attId: str, url: str, payload: dict, reqId: str):
    """push payload to url, retry w/ backoff, dead-letter after max"""
    bindReq(reqId)
    log = getLog()

    async with getSesh() as s:
        att = await s.get(Attempt, attId)
        if not att:
            log.error("attempt gone", attemptId=attId)
            return

        try:
            async with httpx.AsyncClient(timeout=cfg.httpTimeoutSec) as cli:
                resp = await cli.post(url, json=payload)
            code = resp.status_code
            att.httpCode = code

            if 200 <= code < 300:
                att.status = "ok"
                await s.commit()
                log.info("delivered", attemptId=attId, code=code)
                return

            raise httpx.HTTPStatusError(f"bad status {code}", request=resp.request, response=resp)

        except Exception as e:
            att.retries += 1
            errMsg = str(e)
            log.warning("deliver fail", attemptId=attId, retries=att.retries, err=errMsg)

            if att.retries > cfg.maxRetries:
                att.status = "fail"
                s.add(DeadLetter(payload=payload, url=url, err=errMsg))
                await s.commit()
                log.error("dead lettered", attemptId=attId)
                return

            await s.commit()
            delay = calcBackoff(att.retries)
            await ctx["redis"].enqueue_job(
                "deliver", attId, url, payload, reqId, _defer_by=delay
            )
            log.info("requeued", attemptId=attId, delaySec=delay)


async def onStart(ctx):
    setupLog()
    getLog().info("worker up")


class WorkerSettings:
    functions = [deliver]
    on_startup = onStart
    redis_settings = RedisSettings.from_dsn(cfg.redisUrl)
