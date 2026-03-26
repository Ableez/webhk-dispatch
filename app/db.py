import uuid
from datetime import datetime, UTC

from sqlalchemy import String, Boolean, Integer, DateTime, ForeignKey, JSON, Text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.cfg import cfg


class Base(DeclarativeBase):
    pass


def newId() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(UTC)


class Destination(Base):
    """where we push webhooks to"""

    __tablename__ = "destinations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Attempt(Base):
    """every http call we try, pending -> ok/fail"""

    __tablename__ = "delivery_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
    destId: Mapped[str] = mapped_column(
        String(36), ForeignKey("destinations.id"), nullable=False
    )
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    httpCode: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class DeadLetter(Base):
    """gave up after max retries, park it here"""

    __tablename__ = "dead_letters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    err: Mapped[str] = mapped_column(Text, nullable=False)
    abandonedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


_eng = None
_mk = None


def getEngine(url: str | None = None):
    global _eng, _mk
    if _eng is None:
        _eng = create_async_engine(url or cfg.pgUrl, echo=False)
        _mk = async_sessionmaker(_eng, expire_on_commit=False)
    return _eng


def getSesh() -> AsyncSession:
    getEngine()
    return _mk()


async def initDb():
    eng = getEngine()
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
