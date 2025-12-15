"""Pydantic models for provider APIs."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProviderFilter(BaseModel):
    """Provider filter payload."""

    source_address: str = Field(..., description="Origin address")
    destination_address: str = Field(..., description="Destination address")
    provider_type: Optional[str] = None
    routing_type: Optional[str] = None
    schedule_type: Optional[str] = None
    planning_type: Optional[str] = None
    eligibility_req_contains: Optional[str] = None
    eligibility_type: Optional[str] = Field(
        None,
        description="Filter by eligibility type (e.g., 'Senior', 'Disabled', 'Veteran', 'Resident')"
    )
    provider_org: Optional[str] = None
    provider_name__contains: Optional[str] = None
    is_operating: Optional[bool] = None  # kept for backward compatibility; not stored presently
    has_service_zone: Optional[bool] = None
    booking_method: Optional[str] = None
    fare_type: Optional[str] = None


class Provider(BaseModel):
    """Provider record."""

    provider_id: str
    provider_name: str
    provider_type: Optional[str] = None
    routing_type: Optional[str] = None
    schedule_type: Optional[str] = None
    planning_type: Optional[str] = None
    eligibility_req: Optional[str] = None
    provider_org: Optional[str] = None
    service_zone: Optional[Dict[str, Any]] = None
    service_hours: Optional[str] = None
    booking: Optional[str] = None
    website: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_operating: Optional[bool] = None
    has_service_zone: Optional[bool] = None


class ProviderList(BaseModel):
    """List of providers."""

    data: List[Provider]


class GeoCoordinate(BaseModel):
    """Geocoded coordinate."""
    lat: float
    lon: float


class ProviderFilterResult(BaseModel):
    """Result for provider filter endpoint."""

    data: List[Dict[str, Any]]
    source_address: str
    destination_address: str
    origin: Optional[GeoCoordinate] = None
    destination: Optional[GeoCoordinate] = None
    public_transit: Optional[Dict[str, Any]] = None


class GeocodeResponse(BaseModel):
    """Mock geocode lookup response."""

    success: bool
    coordinates: Optional[Dict[str, float]] = None
    message: Optional[str] = None


class ProviderServiceZoneResponse(BaseModel):
    """Response for provider service zone lookup."""

    provider_id: str
    has_service_zone: bool
    raw_data: Optional[Dict[str, Any]] = None
