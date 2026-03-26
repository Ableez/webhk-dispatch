import os
from pathlib import Path

import yaml
from pydantic_settings import BaseSettings


def loadYaml() -> dict:
    """grab config.yaml if it exists, flat dict for pydantic"""
    p = Path(os.getenv("WHK_CONFIG", "config.yaml"))
    if not p.exists():
        return {}
    raw = yaml.safe_load(p.read_text()) or {}

    flat = {}

    pg = raw.get("postgres", {})
    if pg:
        h, port = pg.get("host", "localhost"), pg.get("port", 5432)
        u, pw = pg.get("user", "postgres"), pg.get("password", "postgres")
        db = pg.get("db", "webhk")
        flat["pgUrl"] = f"postgresql+asyncpg://{u}:{pw}@{h}:{port}/{db}"

    rd = raw.get("redis", {})
    if rd.get("url"):
        flat["redisUrl"] = rd["url"]

    srv = raw.get("server", {})
    if srv.get("host"):
        flat["serverHost"] = srv["host"]
    if srv.get("port"):
        flat["serverPort"] = srv["port"]
    if srv.get("workers"):
        flat["serverWorkers"] = srv["workers"]

    dlv = raw.get("delivery", {})
    for k in ("rateLimit", "rateWindowSec", "maxRetries", "baseDelaySec", "httpTimeoutSec"):
        if k in dlv:
            flat[k] = dlv[k]

    return flat


class Cfg(BaseSettings):
    """yaml first, env overrides (WHK_ prefix)"""

    pgUrl: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/webhk"
    redisUrl: str = "redis://localhost:6379/0"
    serverHost: str = "0.0.0.0"
    serverPort: int = 8000
    serverWorkers: int = 1
    rateLimit: int = 10
    rateWindowSec: int = 1
    maxRetries: int = 5
    baseDelaySec: int = 5
    httpTimeoutSec: float = 10.0

    model_config = {"env_prefix": "WHK_"}


cfg = Cfg(**loadYaml())
