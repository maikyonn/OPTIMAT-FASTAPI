"""Integration tests that verify connectivity to the Aurora database."""
from __future__ import annotations

import os

import asyncpg
import pytest

DATABASE_URL = os.getenv("DATABASE_URL")
READER_DATABASE_URL = os.getenv("READER_DATABASE_URL")
DB_SCHEMA = os.getenv("DB_SCHEMA", "optimat")


async def _fetch_one(dsn: str, query: str):
    conn = await asyncpg.connect(dsn=dsn, timeout=10)
    try:
        await conn.execute(f"SET search_path TO {DB_SCHEMA}")
        return await conn.fetchrow(query)
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_writer_connection_can_select_one():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not set; skipping Aurora writer connectivity test")
    row = await _fetch_one(DATABASE_URL, "SELECT 1 AS ok")
    assert row is not None
    assert row["ok"] == 1


@pytest.mark.asyncio
async def test_writer_can_read_providers_table():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not set; skipping providers table check")
    row = await _fetch_one(DATABASE_URL, "SELECT COUNT(*) AS provider_count FROM providers")
    assert row is not None
    assert row["provider_count"] >= 0


@pytest.mark.asyncio
async def test_reader_connection_optional():
    if not READER_DATABASE_URL:
        pytest.skip("READER_DATABASE_URL not set; skipping Aurora reader connectivity test")
    row = await _fetch_one(READER_DATABASE_URL, "SELECT 1 AS ok")
    assert row is not None
    assert row["ok"] == 1
