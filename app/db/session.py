"""Database connection management for Aurora PostgreSQL."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

import asyncpg

from app.core.config import settings

logger = logging.getLogger(__name__)

_writer_pool: Optional[asyncpg.pool.Pool] = None
_reader_pool: Optional[asyncpg.pool.Pool] = None


async def init_db_pools() -> None:
    """Initialize writer/reader connection pools."""
    global _writer_pool, _reader_pool

    if _writer_pool is None:
        logger.info("Creating writer connection pool")
        _writer_pool = await asyncpg.create_pool(
            dsn=str(settings.database_url),
            min_size=settings.db_min_connections,
            max_size=settings.db_max_connections,
            command_timeout=60,
        )

    if settings.reader_database_url and _reader_pool is None:
        logger.info("Creating reader connection pool")
        _reader_pool = await asyncpg.create_pool(
            dsn=str(settings.reader_database_url),
            min_size=settings.db_min_connections,
            max_size=settings.db_max_connections,
            command_timeout=60,
        )


async def close_db_pools() -> None:
    """Close database connection pools."""
    global _writer_pool, _reader_pool

    if _writer_pool is not None:
        await _writer_pool.close()
        _writer_pool = None
    if _reader_pool is not None:
        await _reader_pool.close()
        _reader_pool = None


@asynccontextmanager
async def get_connection(read_only: bool = False) -> AsyncIterator[asyncpg.Connection]:
    """Yield a pooled database connection."""
    if _writer_pool is None:
        raise RuntimeError("Database pool is not initialized")

    pool = _reader_pool if read_only and _reader_pool is not None else _writer_pool
    conn = await pool.acquire()
    try:
        # Include public so PostGIS functions remain visible even when using a custom schema
        await conn.execute(f"SET search_path TO {settings.db_schema}, public")
        yield conn
    finally:
        await pool.release(conn)
