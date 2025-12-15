"""Google Geocoding service integration."""
from __future__ import annotations

import logging
from typing import Dict, Optional, Tuple

import httpx

from app.core.config import settings
from app.schemas.providers import GeocodeResponse

logger = logging.getLogger(__name__)

PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
PLACES_FIELD_MASK = "places.location,places.displayName,places.formattedAddress"


async def _call_google_geocode(address: str) -> Tuple[Optional[Dict[str, float]], Optional[str]]:
    headers = {
        "X-Goog-Api-Key": settings.google_maps_api_key,
        "X-Goog-FieldMask": PLACES_FIELD_MASK,
        "Content-Type": "application/json",
        "Referer": "http://localhost",
    }
    payload = {"textQuery": address}
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(PLACES_SEARCH_URL, headers=headers, json=payload)

    if response.status_code != httpx.codes.OK:
        logger.error("Google Places API error %s: %s", response.status_code, response.text)
        return None, response.text

    data = response.json()
    places = data.get("places") or []
    if not places:
        warning = f"No places found for '{address}'"
        logger.warning(warning)
        return None, warning

    place = places[0]
    location_payload = place.get("location") or {}
    latlng = None

    # The Places API may return either a nested latLng object or direct latitude/longitude keys.
    if isinstance(location_payload, dict):
        if location_payload.get("latLng"):
            latlng = location_payload["latLng"]
        elif {"latitude", "longitude"} <= location_payload.keys():
            latlng = {
                "latitude": location_payload["latitude"],
                "longitude": location_payload["longitude"],
            }

    if not latlng:
        warning = f"Places result missing location for '{address}'"
        logger.warning(warning)
        return None, warning

    try:
        latitude = float(latlng["latitude"])  # type: ignore[index]
        longitude = float(latlng["longitude"])  # type: ignore[index]
    except (TypeError, ValueError, KeyError) as exc:
        warning = f"Invalid coordinates returned for '{address}': {exc}"
        logger.warning(warning)
        return None, warning

    return {"latitude": latitude, "longitude": longitude}, None


async def geocode_address(address: str) -> GeocodeResponse:
    """Geocode an address using Google Maps Geocoding API."""
    if not address.strip():
        return GeocodeResponse(success=False, message="Address is required")

    try:
        coordinates, error = await _call_google_geocode(address)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Geocoding request failed")
        return GeocodeResponse(success=False, message=str(exc))

    if not coordinates:
        return GeocodeResponse(success=False, message=error or "Geocoding failed")

    return GeocodeResponse(success=True, coordinates=coordinates)
