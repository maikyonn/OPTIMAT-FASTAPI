"""Application lifecycle events."""
from __future__ import annotations

from typing import Callable

from fastapi import FastAPI

from app.core.logging import configure_logging
from app.db.session import close_db_pools, init_db_pools


def create_startup_handler(app: FastAPI) -> Callable[[], None]:
    async def startup() -> None:
        configure_logging()
        await init_db_pools()

    return startup


def create_shutdown_handler(app: FastAPI) -> Callable[[], None]:
    async def shutdown() -> None:
        await close_db_pools()

    return shutdown
