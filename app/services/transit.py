"""Transit data services."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Literal

from app.db.session import get_connection
from app.db.utils import records_to_list


async def list_tri_delta_trips() -> List[Dict[str, Any]]:
    """Fetch historical Tri Delta Transit trips from Aurora."""
    query = """
        SELECT
            "Trip ID" AS trip_id,
            "Origin Address" AS origin_address,
            "Origin City" AS origin_city,
            "Destination Address" AS destination_address,
            "Destination City" AS destination_city,
            "Duration (hours)" AS duration_hours,
            "Origin Latitude" AS origin_latitude,
            "Origin Longitude" AS origin_longitude,
            "Destination Latitude" AS destination_latitude,
            "Destination Longitude" AS destination_longitude,
            "Origin Geometry" AS origin_geometry,
            "Destination Geometry" AS destination_geometry
        FROM tri_delta_transit
        ORDER BY "Trip ID"
    """
    async with get_connection(read_only=True) as conn:
        records = await conn.fetch(query)
    return records_to_list(records)


async def list_tri_delta_route_overlays(mode: Literal["driving", "transit"]) -> List[Dict[str, Any]]:
    """Fetch cached driving or transit routes for all Tri Delta trips."""
    if mode not in {"driving", "transit"}:
        raise ValueError(f"Unsupported route mode: {mode}")

    prefix = "driving" if mode == "driving" else "transit"
    query = f"""
        SELECT
            trip_id,
            {prefix}_summary AS summary,
            {prefix}_distance_meters AS distance_meters,
            {prefix}_duration_seconds AS duration_seconds,
            {prefix}_polyline AS polyline,
            COALESCE({prefix}_warnings, '[]'::jsonb) AS warnings
        FROM transit_driving_driving
        WHERE {prefix}_polyline IS NOT NULL
        ORDER BY trip_id
    """
    async with get_connection(read_only=True) as conn:
        records = await conn.fetch(query)

    data = records_to_list(records)
    for item in data:
        item["mode"] = mode
        warnings = item.get("warnings")
        if isinstance(warnings, str):
            try:
                warnings = json.loads(warnings)
            except json.JSONDecodeError:
                warnings = []
        item["warnings"] = warnings or []
    return data
