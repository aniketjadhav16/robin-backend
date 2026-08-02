from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    # SQLAlchemy's defaults (pool_size=5, max_overflow=10) add up to 15 --
    # exactly Supabase's Session Pooler cap for this project. That leaves zero
    # headroom for anything else (a `--reload` worker restart, Alembic,
    # Supabase Studio), so any of those alongside this app trips
    # "max clients reached in session mode". Capped well under the pooler's
    # limit so this app can never single-handedly exhaust it.
    pool_size=5,
    max_overflow=2,
    # Supabase's pooler (Supavisor) silently closes connections that sit idle
    # too long. pool_pre_ping only validates connections being *reused* from
    # the pool -- it doesn't cover a connection's one-time initial setup, so
    # a fresh connection opened after the pooler already dropped its end
    # still fails with "connection was closed in the middle of operation".
    # Recycling proactively, well under the pooler's own idle timeout, keeps
    # the app from ever holding a connection the pooler considers dead.
    pool_recycle=300,
    # Supabase's connection pooler (Supavisor) rotates the underlying Postgres
    # connection per checkout, so asyncpg's client-side prepared-statement
    # cache goes stale/collides across requests. Disabling it trades a small
    # amount of per-query overhead for correctness against a pooled backend.
    connect_args={"statement_cache_size": 0},
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
