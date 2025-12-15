"""Provider-related database operations."""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from asyncpg import Record

from app.db.session import get_connection
from app.db.utils import record_to_dict, records_to_list
from app.schemas.providers import ProviderFilter
from app.services.public_transit import fetch_public_transit_route
from app.services.geocoding import geocode_address

logger = logging.getLogger(__name__)


def _normalize_provider(record: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce provider fields into the shapes Pydantic expects."""
    record = dict(record)
    if "provider_id" in record:
        record["provider_id"] = str(record["provider_id"])
    if "service_zone" in record and isinstance(record["service_zone"], str):
        try:
            record["service_zone"] = json.loads(record["service_zone"])
        except json.JSONDecodeError:
            logger.warning("Failed to parse service_zone JSON for provider %s", record.get("provider_id"))
    return record


async def list_providers() -> List[Dict[str, Any]]:
    """Return the full provider catalog."""
    query = """
        SELECT
            p.id::text        AS provider_uuid,
            p.provider_id,
            p.provider_name,
            p.provider_type,
            p.routing_type,
            p.schedule_type,
            p.planning_type,
            p.eligibility_reqs,
            p.booking,
            p.fare,
            p.service_hours,
            p.service_zone,
            p.website,
            p.provider_org,
            p.contacts,
            p.contacts->>'phone' AS phone,
            p.contacts->>'email' AS email,
            NULL::numeric      AS latitude,
            NULL::numeric      AS longitude,
            NULL::boolean      AS is_operating,
            (p.service_zone IS NOT NULL) AS has_service_zone,
            p.created_at
        FROM optimat.providers p
        ORDER BY p.provider_name
    """
    async with get_connection(read_only=True) as conn:
        records = await conn.fetch(query)
    return [_normalize_provider(rec) for rec in records_to_list(records)]


async def search_providers(query_text: str) -> List[Dict[str, Any]]:
    """Search providers by text query."""
    query = """
        SELECT
            p.id::text        AS provider_uuid,
            p.provider_id,
            p.provider_name,
            p.provider_type,
            p.routing_type,
            p.schedule_type,
            p.planning_type,
            p.eligibility_reqs,
            p.booking,
            p.fare,
            p.service_hours,
            p.service_zone,
            p.website,
            p.provider_org,
            p.contacts,
            p.contacts->>'phone' AS phone,
            p.contacts->>'email' AS email,
            NULL::numeric      AS latitude,
            NULL::numeric      AS longitude,
            NULL::boolean      AS is_operating,
            (p.service_zone IS NOT NULL) AS has_service_zone,
            p.created_at
        FROM optimat.providers p
        WHERE p.provider_name ILIKE $1
           OR p.provider_org ILIKE $1
           OR p.provider_type ILIKE $1
           OR (p.eligibility_reqs::text ILIKE $1)
        ORDER BY p.provider_name
        LIMIT 25
    """
    async with get_connection(read_only=True) as conn:
        records = await conn.fetch(query, f"%{query_text}%")
    return [_normalize_provider(rec) for rec in records_to_list(records)]


def _build_filter_sql(
    payload: ProviderFilter, origin_lon: float, origin_lat: float, dest_lon: float, dest_lat: float
) -> Tuple[str, List[Any]]:
    """Construct SQL where clause for provider filters, including spatial containment."""
    conditions: List[str] = []
    params: List[Any] = []

    def add_condition(clause: str, value: Any) -> None:
        params.append(value)
        conditions.append(clause)

    if payload.provider_type:
        add_condition("p.provider_type = $%d" % (len(params) + 1), payload.provider_type)
    if payload.routing_type:
        add_condition("p.routing_type = $%d" % (len(params) + 1), payload.routing_type)
    if payload.schedule_type:
        add_condition("p.schedule_type->>'schedule_type' = $%d" % (len(params) + 1), payload.schedule_type)
    if payload.planning_type:
        add_condition("p.planning_type = $%d" % (len(params) + 1), payload.planning_type)
    if payload.eligibility_req_contains:
        add_condition(
            """
            EXISTS (
                SELECT 1
                FROM jsonb_array_elements_text(
                    COALESCE(
                        CASE jsonb_typeof(p.eligibility_reqs)
                            WHEN 'array' THEN p.eligibility_reqs
                            ELSE p.eligibility_reqs->'eligibility_reqs'
                        END,
                        '[]'::jsonb
                    )
                ) AS req(elem)
                WHERE req.elem ILIKE $%d
            )
            """ % (len(params) + 1),
            f"%{payload.eligibility_req_contains}%",
        )
    if payload.eligibility_type:
        # Filter by eligibility_type field within the JSONB array of objects
        # Structure: {"eligibility_reqs": [{"eligibility_type": "Senior", "eligibility_req": "..."}]}
        add_condition(
            """
            EXISTS (
                SELECT 1
                FROM jsonb_array_elements(
                    COALESCE(
                        CASE jsonb_typeof(p.eligibility_reqs)
                            WHEN 'array' THEN p.eligibility_reqs
                            ELSE p.eligibility_reqs->'eligibility_reqs'
                        END,
                        '[]'::jsonb
                    )
                ) AS req(elem)
                WHERE req.elem->>'eligibility_type' ILIKE $%d
            )
            """ % (len(params) + 1),
            f"%{payload.eligibility_type}%",
        )
    if payload.provider_org:
        add_condition("p.provider_org = $%d" % (len(params) + 1), payload.provider_org)
    if payload.provider_name__contains:
        add_condition("p.provider_name ILIKE $%d" % (len(params) + 1), f"%{payload.provider_name__contains}%")
    if payload.booking_method:
        add_condition("p.booking->>'method' = $%d" % (len(params) + 1), payload.booking_method)
    if payload.fare_type:
        add_condition("p.fare->>'type' = $%d" % (len(params) + 1), payload.fare_type)
    if payload.has_service_zone is not None:
        conditions.append("p.service_zone IS NOT NULL" if payload.has_service_zone else "p.service_zone IS NULL")

    origin_lon_idx = len(params) + 1
    origin_lat_idx = len(params) + 2
    dest_lon_idx = len(params) + 3
    dest_lat_idx = len(params) + 4
    params.extend([origin_lon, origin_lat, dest_lon, dest_lat])

    conditions.append(
        f"""
        p.service_zone IS NOT NULL
        AND EXISTS (
            SELECT 1
            FROM jsonb_array_elements(p.service_zone->'features') f
            WHERE public.ST_Contains(
                public.ST_SetSRID(public.ST_GeomFromGeoJSON((f->'geometry')::text), 4326),
                public.ST_SetSRID(public.ST_MakePoint(${origin_lon_idx}, ${origin_lat_idx}), 4326)
            )
        )
        AND EXISTS (
            SELECT 1
            FROM jsonb_array_elements(p.service_zone->'features') f
            WHERE public.ST_Contains(
                public.ST_SetSRID(public.ST_GeomFromGeoJSON((f->'geometry')::text), 4326),
                public.ST_SetSRID(public.ST_MakePoint(${dest_lon_idx}, ${dest_lat_idx}), 4326)
            )
        )
        """
    )

    where_clause = " WHERE " + " AND ".join(conditions)
    return where_clause, params


async def filter_providers(payload: ProviderFilter) -> Dict[str, Any]:
    """Filter providers with spatial containment and rich attribute filters."""

    origin_geo = await geocode_address(payload.source_address)
    dest_geo = await geocode_address(payload.destination_address)

    if not origin_geo.success or not dest_geo.success or not origin_geo.coordinates or not dest_geo.coordinates:
        return {
            "data": [],
            "source_address": payload.source_address,
            "destination_address": payload.destination_address,
            "public_transit": None,
            "message": "Failed to geocode one or both addresses",
        }

    o_lon = origin_geo.coordinates["longitude"]
    o_lat = origin_geo.coordinates["latitude"]
    d_lon = dest_geo.coordinates["longitude"]
    d_lat = dest_geo.coordinates["latitude"]

    where_clause, params = _build_filter_sql(payload, o_lon, o_lat, d_lon, d_lat)

    query = f"""
        SELECT
            p.id::text        AS provider_uuid,
            p.provider_id,
            p.provider_name,
            p.provider_type,
            p.routing_type,
            p.schedule_type,
            p.planning_type,
            p.eligibility_reqs,
            p.booking,
            p.fare,
            p.service_hours,
            p.service_zone,
            p.website,
            p.provider_org,
            p.contacts,
            p.contacts->>'phone' AS phone,
            p.contacts->>'email' AS email,
            NULL::numeric      AS latitude,
            NULL::numeric      AS longitude,
            NULL::boolean      AS is_operating,
            (p.service_zone IS NOT NULL) AS has_service_zone,
            p.created_at
        FROM optimat.providers p
        {where_clause}
        ORDER BY p.provider_name
        LIMIT 200
    """

    async with get_connection(read_only=True) as conn:
        records = await conn.fetch(query, *params)

    providers = [_normalize_provider(rec) for rec in records_to_list(records)]
    public_transit = await fetch_public_transit_route(
        payload.source_address, payload.destination_address
    )
    return {
        "data": providers,
        "source_address": payload.source_address,
        "destination_address": payload.destination_address,
        "public_transit": public_transit,
        "origin": {"lat": o_lat, "lon": o_lon},
        "destination": {"lat": d_lat, "lon": d_lon},
    }


async def get_provider_service_zone(provider_id: str) -> Dict[str, Any]:
    """Retrieve service zone details for a given provider."""
    query = """
        SELECT
            p.id::text AS provider_id,
            p.service_zone,
            (p.service_zone IS NOT NULL) AS has_service_zone
        FROM optimat.providers p
        WHERE p.id::text = $1
    """
    async with get_connection(read_only=True) as conn:
        record: Optional[Record] = await conn.fetchrow(query, provider_id)

    if record is None:
        return {
            "provider_id": provider_id,
            "has_service_zone": False,
            "raw_data": None,
        }

    data = _normalize_provider(record_to_dict(record) or {})
    return {
        "provider_id": data.get("provider_id"),
        "has_service_zone": bool(data.get("has_service_zone")),
        "raw_data": data.get("service_zone"),
    }
