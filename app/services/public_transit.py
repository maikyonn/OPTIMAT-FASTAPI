"""Wrapper around external public transit routing service."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


async def fetch_public_transit_route(origin: str, destination: str) -> Optional[Dict[str, Any]]:
    """Call the public transit API and return journey details if available."""
    if not settings.public_transit_api_url:
        return None

    params = {"origin": origin, "destination": destination}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(settings.public_transit_api_url, params=params)
            if resp.status_code == httpx.codes.OK:
                return resp.json()
            logger.warning("Public transit API returned non-success status %s", resp.status_code)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Public transit API request failed: %s", exc)
    return None
