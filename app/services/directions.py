"""Integration with Google Directions API."""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings
from app.schemas.routes import GoogleRouteResponse, RouteLeg, RouteStep

logger = logging.getLogger(__name__)

DIRECTIONS_URL = "https://maps.googleapis.com/maps/api/directions/json"


def _parse_steps(steps: List[Dict[str, Any]]) -> List[RouteStep]:
    parsed_steps: List[RouteStep] = []
    for step in steps or []:
        distance = step.get("distance") or {}
        duration = step.get("duration") or {}
        parsed_steps.append(
            RouteStep(
                instruction=step.get("html_instructions"),
                distance_text=distance.get("text"),
                distance_meters=distance.get("value"),
                duration_text=duration.get("text"),
                duration_seconds=duration.get("value"),
                travel_mode=step.get("travel_mode"),
                polyline=(step.get("polyline") or {}).get("points"),
            )
        )
    return parsed_steps


def _parse_legs(legs: List[Dict[str, Any]]) -> List[RouteLeg]:
    parsed: List[RouteLeg] = []
    for leg in legs or []:
        distance = leg.get("distance") or {}
        duration = leg.get("duration") or {}
        parsed.append(
            RouteLeg(
                start_address=leg.get("start_address"),
                end_address=leg.get("end_address"),
                distance_text=distance.get("text"),
                distance_meters=distance.get("value"),
                duration_text=duration.get("text"),
                duration_seconds=duration.get("value"),
                steps=_parse_steps(leg.get("steps") or []),
            )
        )
    return parsed


def _aggregate_metric(legs: List[RouteLeg], attr: str) -> Optional[int]:
    values = [getattr(leg, attr) for leg in legs if getattr(leg, attr) is not None]
    if not values:
        return None
    return sum(values)


async def _call_google_directions(
    origin: str,
    destination: str,
    extra_params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    params = {
        "origin": origin,
        "destination": destination,
        "key": settings.google_maps_api_key,
    }
    if extra_params:
        params.update(extra_params)

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(DIRECTIONS_URL, params=params)

    if response.status_code != httpx.codes.OK:
        logger.error(
            "Google Directions API HTTP error %s: %s",
            response.status_code,
            response.text,
        )
        raise RuntimeError(
            f"Directions API returned HTTP {response.status_code}: {response.text}"
        )

    return response.json()


async def get_directions(
    origin: str,
    destination: str,
    *,
    extra_params: Optional[Dict[str, Any]] = None,
) -> GoogleRouteResponse:
    """Retrieve and format Google Directions data for the client."""
    if not origin.strip() or not destination.strip():
        return GoogleRouteResponse(success=False, message="Origin and destination are required")

    try:
        payload = await _call_google_directions(origin, destination, extra_params=extra_params)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Directions request failed")
        return GoogleRouteResponse(success=False, message=str(exc))

    status = payload.get("status")
    if status != "OK":
        message = payload.get("error_message") or status or "Directions request failed"
        logger.warning("Directions API returned status %s: %s", status, message)
        return GoogleRouteResponse(success=False, message=message, warnings=payload.get("warnings", []))

    routes = payload.get("routes") or []
    if not routes:
        return GoogleRouteResponse(success=False, message="No routes found")

    primary = routes[0]
    legs = _parse_legs(primary.get("legs") or [])

    duration_seconds = _aggregate_metric(legs, "duration_seconds")
    distance_meters = _aggregate_metric(legs, "distance_meters")

    duration_text = legs[0].duration_text if legs else None
    distance_text = legs[0].distance_text if legs else None

    return GoogleRouteResponse(
        success=True,
        summary=primary.get("summary"),
        distance_text=distance_text,
        distance_meters=distance_meters,
        duration_text=duration_text,
        duration_seconds=duration_seconds,
        polyline=(primary.get("overview_polyline") or {}).get("points"),
        legs=legs,
        warnings=primary.get("warnings") or payload.get("warnings") or [],
        raw={
            "status": status,
            "routes": routes,
        },
    )


async def get_transit_directions(origin: str, destination: str) -> GoogleRouteResponse:
    """Retrieve and format a public transit route via Google Directions."""
    return await get_directions(
        origin,
        destination,
        extra_params={
            "mode": "transit",
            "transit_routing_preference": "less_walking",
        },
    )
