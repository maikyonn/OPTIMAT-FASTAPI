"""Schemas for routing responses."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DirectionsRequest(BaseModel):
    """Payload containing origin and destination places."""

    origin: str = Field(..., min_length=1, description="Origin address or place name")
    destination: str = Field(..., min_length=1, description="Destination address or place name")


class RouteStep(BaseModel):
    """Simplified representation of a route instruction step."""

    instruction: Optional[str] = Field(None, description="HTML instructions for the step")
    distance_text: Optional[str] = None
    distance_meters: Optional[int] = None
    duration_text: Optional[str] = None
    duration_seconds: Optional[int] = None
    travel_mode: Optional[str] = None
    polyline: Optional[str] = Field(None, description="Encoded polyline for the step path")


class RouteLeg(BaseModel):
    """Aggregates a set of steps between the origin and destination."""

    start_address: Optional[str] = None
    end_address: Optional[str] = None
    distance_text: Optional[str] = None
    distance_meters: Optional[int] = None
    duration_text: Optional[str] = None
    duration_seconds: Optional[int] = None
    steps: List[RouteStep] = Field(default_factory=list)


class GoogleRouteResponse(BaseModel):
    """Formatted response for a Google Directions request."""

    success: bool
    message: Optional[str] = None
    summary: Optional[str] = None
    distance_text: Optional[str] = None
    distance_meters: Optional[int] = None
    duration_text: Optional[str] = None
    duration_seconds: Optional[int] = None
    polyline: Optional[str] = Field(None, description="Encoded polyline for the overall route")
    legs: List[RouteLeg] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    raw: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Subset of the raw response returned by Google for debugging",
    )

