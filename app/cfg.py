from pydantic_settings import BaseSettings


class Cfg(BaseSettings):
    """env driven config, sensible defaults for local dev"""

    pgUrl: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/webhk"
    redisUrl: str = "redis://localhost:6379/0"
    rateLimit: int = 10
    rateWindowSec: int = 1
    maxRetries: int = 5
    baseDelaySec: int = 5
    httpTimeoutSec: float = 10.0

    model_config = {"env_prefix": "WHK_"}


cfg = Cfg()
