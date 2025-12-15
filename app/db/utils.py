"""Shared database utility helpers."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

import asyncpg


def record_to_dict(record: Optional[asyncpg.Record]) -> Optional[Dict[str, Any]]:
    """Convert an asyncpg record to a plain dictionary."""
    if record is None:
        return None
    return dict(record)


def records_to_list(records: Iterable[asyncpg.Record]) -> List[Dict[str, Any]]:
    """Convert asyncpg records to list of dictionaries."""
    return [dict(item) for item in records]
