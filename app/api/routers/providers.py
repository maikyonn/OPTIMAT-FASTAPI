"""Provider API endpoints."""
from __future__ import annotations

from typing import List, Literal

from fastapi import APIRouter, Query

from app.schemas.providers import (
    GeocodeResponse,
    ProviderFilter,
    ProviderFilterResult,
    ProviderList,
    ProviderServiceZoneResponse,
)
from app.schemas.routes import DirectionsRequest, GoogleRouteResponse
from app.schemas.transit import TriDeltaRouteOverlay, TriDeltaTrip
from app.services import providers as provider_service
from app.services.geocoding import geocode_address
from app.services.directions import get_directions, get_transit_directions
from app.services.transit import list_tri_delta_route_overlays, list_tri_delta_trips

router = APIRouter(tags=["providers"])


@router.get("/providers", response_model=ProviderList)
async def get_providers() -> ProviderList:
    """Return the provider catalog."""
    data = await provider_service.list_providers()
    return ProviderList(data=data)


@router.post("/providers/filter", response_model=ProviderFilterResult)
async def filter_providers(payload: ProviderFilter) -> ProviderFilterResult:
    """Filter providers by trip/request metadata."""
    result = await provider_service.filter_providers(payload)
    return ProviderFilterResult(**result)


@router.get("/providers/geocode", response_model=GeocodeResponse)
async def geocode(address: str = Query(..., description="Address to geocode")) -> GeocodeResponse:
    """Geocode endpoint backed by Google Maps Geocoding API."""
    return await geocode_address(address)


@router.get("/providers/{provider_id}/service-zone", response_model=ProviderServiceZoneResponse)
async def provider_service_zone(provider_id: str) -> ProviderServiceZoneResponse:
    """Return provider service zone metadata."""
    data = await provider_service.get_provider_service_zone(provider_id)
    return ProviderServiceZoneResponse(**data)


@router.get("/providers/search")
async def search_providers(q: str = Query(..., min_length=2)):
    """Search providers by string query."""
    return await provider_service.search_providers(q)


@router.post("/providers/routes/google-directions", response_model=GoogleRouteResponse)
async def google_directions(payload: DirectionsRequest) -> GoogleRouteResponse:
    """Fetch a route between origin and destination using Google Directions API."""
    return await get_directions(payload.origin, payload.destination)


@router.post("/providers/routes/google-directions/transit", response_model=GoogleRouteResponse)
async def google_transit_directions(payload: DirectionsRequest) -> GoogleRouteResponse:
    """Fetch a public transit route between origin and destination via Google Directions API."""
    return await get_transit_directions(payload.origin, payload.destination)


@router.get("/providers/map")
async def providers_map():
    """Simple map data endpoint returning provider points."""
    providers = await provider_service.list_providers()
    features = []
    for provider in providers:
        if provider.get("latitude") is None or provider.get("longitude") is None:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [provider["longitude"], provider["latitude"]],
                },
                "properties": {
                    "provider_id": provider["provider_id"],
                    "provider_name": provider["provider_name"],
                    "provider_type": provider.get("provider_type"),
                    "provider_org": provider.get("provider_org"),
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


@router.get("/tri-delta-transit/trips", response_model=List[TriDeltaTrip])
async def tri_delta_trips() -> List[TriDeltaTrip]:
    """Return historical Tri Delta Transit trip records."""
    trips = await list_tri_delta_trips()
    return [TriDeltaTrip(**trip) for trip in trips]


@router.get("/tri-delta-transit/routes", response_model=List[TriDeltaRouteOverlay])
async def tri_delta_routes(
    mode: Literal["driving", "transit"] = Query(
        "driving",
        description="Route mode to return; driving returns street routes, transit returns public transit paths",
    ),
) -> List[TriDeltaRouteOverlay]:
    """Return cached Google Directions routes for each Tri Delta trip."""
    routes = await list_tri_delta_route_overlays(mode)
    return [TriDeltaRouteOverlay(**route) for route in routes]
