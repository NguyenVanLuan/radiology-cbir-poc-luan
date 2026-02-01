import os
import asyncpg

DB_DSN = os.getenv("DB_DSN", "postgresql://postgres:1234@localhost:5432/postgres")

_pool: asyncpg.Pool | None = None

async def init_pool():
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DB_DSN)
    return _pool

async def get_db():
    """Dependency for FastAPI to get a database connection"""
    pool = await init_pool()
    async with pool.acquire() as conn:
        yield conn
