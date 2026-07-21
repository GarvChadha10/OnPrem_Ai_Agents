"""
Ticket Database — Postgres adapter.
"""
from contextlib import asynccontextmanager

@asynccontextmanager
async def get_db():
    """Return a postgres connection from long_term_memory pool."""
    from services.memory.long_term import get_long_term_memory
    lt = get_long_term_memory()
    pool = await lt.get_pool()
    async with pool.acquire() as connection:
        yield connection

async def init_db() -> None:
    """No-op. Table migrations are handled centrally by the orchestrator service."""
    pass
