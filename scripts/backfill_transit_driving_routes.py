"""Populate cached driving and transit routes for Tri Delta trips."""
from __future__ import annotations

import asyncio
import json
import logging
import pathlib
import sys
from typing import Any, Dict, Optional, Sequence

import asyncpg

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

from app.core.config import settings  # noqa: E402
from app.services.directions import get_directions, get_transit_directions  # noqa: E402

logger = logging.getLogger("backfill")

QUERY_TRIPS = """
    SELECT
        "Trip ID" AS trip_id,
        "Origin Address" AS origin_address,
        "Origin City" AS origin_city,
        "Destination Address" AS destination_address,
        "Destination City" AS destination_city
    FROM optimat.tri_delta_transit
    ORDER BY "Trip ID"
"""

UPSERT_ROUTE = """
    INSERT INTO optimat.transit_driving_driving (
        trip_id,
        driving_summary,
        driving_distance_meters,
        driving_duration_seconds,
        driving_polyline,
        driving_warnings,
        driving_raw,
        transit_summary,
        transit_distance_meters,
        transit_duration_seconds,
        transit_polyline,
        transit_warnings,
        transit_raw,
        updated_at
    )
    VALUES (
        $1, $2, $3, $4, $5, $6::jsonb, $7::jsonb,
        $8, $9, $10, $11, $12::jsonb, $13::jsonb, now()
    )
    ON CONFLICT (trip_id) DO UPDATE SET
        driving_summary = EXCLUDED.driving_summary,
        driving_distance_meters = EXCLUDED.driving_distance_meters,
        driving_duration_seconds = EXCLUDED.driving_duration_seconds,
        driving_polyline = EXCLUDED.driving_polyline,
        driving_warnings = EXCLUDED.driving_warnings,
        driving_raw = EXCLUDED.driving_raw,
        transit_summary = EXCLUDED.transit_summary,
        transit_distance_meters = EXCLUDED.transit_distance_meters,
        transit_duration_seconds = EXCLUDED.transit_duration_seconds,
        transit_polyline = EXCLUDED.transit_polyline,
        transit_warnings = EXCLUDED.transit_warnings,
        transit_raw = EXCLUDED.transit_raw,
        updated_at = now()
"""


def _format_address(address: Optional[str], city: Optional[str]) -> Optional[str]:
    address = (address or "").strip()
    city = (city or "").strip()
    if address and city:
        return f"{address}, {city}"
    if address:
        return address
    if city:
        return city
    return None


def _route_payload(route) -> Dict[str, Any]:
    """Extract serialisable fields from a GoogleRouteResponse."""
    if route is None:
        return {
            "summary": None,
            "distance_meters": None,
            "duration_seconds": None,
            "polyline": None,
            "warnings": [],
            "raw": None,
        }

    data = route.model_dump()
    return {
        "summary": data.get("summary"),
        "distance_meters": data.get("distance_meters"),
        "duration_seconds": data.get("duration_seconds"),
        "polyline": data.get("polyline"),
        "warnings": data.get("warnings") or [],
        "raw": data.get("raw"),
        "success": data.get("success", False),
        "message": data.get("message"),
    }


async def _process_trip(
    pool: asyncpg.Pool,
    trip: asyncpg.Record,
    semaphore: asyncio.Semaphore,
) -> None:
    trip_id = trip["trip_id"]
    origin = _format_address(trip["origin_address"], trip["origin_city"])
    destination = _format_address(trip["destination_address"], trip["destination_city"])

    if not origin or not destination:
        logger.warning("Trip %s missing origin or destination; skipping", trip_id)
        return

    async with semaphore:
        driving = await get_directions(origin, destination)

    async with semaphore:
        transit = await get_transit_directions(origin, destination)

    driving_data = _route_payload(driving)
    transit_data = _route_payload(transit)

    # Append failure messages as warnings if needed
    if not driving_data.get("success"):
        warning = driving_data.get("message")
        if warning:
            driving_data.setdefault("warnings", []).append(warning)
    if not transit_data.get("success"):
        warning = transit_data.get("message")
        if warning:
            transit_data.setdefault("warnings", []).append(warning)

    async with pool.acquire() as conn:
        await conn.execute(
            UPSERT_ROUTE,
            trip_id,
            driving_data.get("summary"),
            driving_data.get("distance_meters"),
            driving_data.get("duration_seconds"),
            driving_data.get("polyline"),
            json.dumps(driving_data.get("warnings", [])),
            json.dumps(driving_data.get("raw")),
            transit_data.get("summary"),
            transit_data.get("distance_meters"),
            transit_data.get("duration_seconds"),
            transit_data.get("polyline"),
            json.dumps(transit_data.get("warnings", [])),
            json.dumps(transit_data.get("raw")),
        )

    logger.info(
        "Processed trip %s (driving_success=%s, transit_success=%s)",
        trip_id,
        driving_data.get("success"),
        transit_data.get("success"),
    )


async def main(concurrency: int = 4) -> None:
    pool = await asyncpg.create_pool(str(settings.database_url), min_size=1, max_size=concurrency)

    async with pool.acquire() as conn:
        trips: Sequence[asyncpg.Record] = await conn.fetch(QUERY_TRIPS)

    logger.info("Found %s trips to process", len(trips))
    semaphore = asyncio.Semaphore(concurrency)

    try:
        await asyncio.gather(*(_process_trip(pool, trip, semaphore) for trip in trips))
    finally:
        await pool.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(main())
