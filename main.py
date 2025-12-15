"""Uvicorn entrypoint."""
from __future__ import annotations

import uvicorn

from app.main import app
from app.core.config import settings


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=settings.environment == "development",
    )
