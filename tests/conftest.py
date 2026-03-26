import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.db as dbMod
from app.db import Base


@pytest_asyncio.fixture
async def db():
    """in-mem sqlite, fresh per test"""
    eng = create_async_engine("sqlite+aiosqlite:///:memory:")
    mk = async_sessionmaker(eng, expire_on_commit=False)
    dbMod._eng = eng
    dbMod._mk = mk
    async with eng.begin() as c:
        await c.run_sync(Base.metadata.create_all)
    yield mk
    await eng.dispose()
    dbMod._eng = None
    dbMod._mk = None


@pytest.fixture
def fakeArq():
    class _Arq:
        def __init__(self):
            self.jobs = []

        async def enqueue_job(self, fn, *a, **kw):
            self.jobs.append((fn, a, kw))

    return _Arq()
