"""Pydantic models for transit-related endpoints."""
from __future__ import annotations

from datetime import date, time
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class TriDeltaTrip(BaseModel):
    trip_id: int = Field(..., description="Unique identifier of the historical trip")
    origin_address: str
    origin_city: str
    destination_address: str
    destination_city: str
    duration_hours: float
    origin_latitude: Optional[float] = None
    origin_longitude: Optional[float] = None
    destination_latitude: Optional[float] = None
    destination_longitude: Optional[float] = None
    origin_geometry: Optional[str] = None
    destination_geometry: Optional[str] = None


class TriDeltaRouteOverlay(BaseModel):
    trip_id: int = Field(..., description="Trip identifier shared with historical trip records")
    mode: Literal["driving", "transit"]
    summary: Optional[str] = Field(None, description="Route summary or primary road")
    distance_meters: Optional[int] = None
    duration_seconds: Optional[int] = None
    polyline: Optional[str] = Field(None, description="Encoded polyline representing the route path")
    warnings: List[str] = Field(default_factory=list, description="Warnings returned by Google Directions")


class TripRecordPair(BaseModel):
    service_date: date = Field(..., description="Service date for the paired trip events")
    trip_id: str = Field(..., description="Trip identifier as used in the manifest")
    provider_id: Optional[int] = Field(
        None, description="Provider identifier associated with the trip, if present"
    )
    route: Optional[str] = Field(None, description="Route code for the trip (e.g., MED2A)")
    vehicle: Optional[str] = Field(None, description="Vehicle number assigned to the trip")
    pickup_count: int = Field(0, description="Number of pickup stops recorded for the trip")
    drop_count: int = Field(0, description="Number of drop stops recorded for the trip")
    lyard_time: Optional[time] = Field(None, description="Time the vehicle left the yard")
    ryard_time: Optional[time] = Field(None, description="Time the vehicle returned to the yard")
    first_pick_address: Optional[str] = Field(None, description="First pickup location address")
    first_pick_city: Optional[str] = Field(None, description="City for the first pickup location")
    last_drop_address: Optional[str] = Field(None, description="Last drop-off address")
    last_drop_city: Optional[str] = Field(None, description="City for the last drop-off")
    outbound_minutes: Optional[float] = Field(
        None, description="Minutes from leaving the yard to the first service stop"
    )
    inbound_minutes: Optional[float] = Field(
        None, description="Minutes from final service stop back to the yard"
    )
    activity_minutes: Optional[float] = Field(
        None, description="Minutes spent serving pickups/drops between yard departures/returns"
    )


class TripRecordPairSummary(BaseModel):
    service_date: date = Field(..., description="Service date represented by the summary")
    pair_count: int = Field(..., description="Number of paired trips detected for the date")
    average_outbound_minutes: Optional[float] = Field(
        None, description="Average outbound duration in minutes (leave yard to first stop)"
    )
    average_inbound_minutes: Optional[float] = Field(
        None, description="Average inbound duration in minutes (last stop back to yard)"
    )
    average_activity_minutes: Optional[float] = Field(
        None, description="Average activity minutes spent serving passengers"
    )


class TripRecordHotspot(BaseModel):
    label: str = Field(..., description="Street-level address label for the hotspot")
    city: Optional[str] = Field(None, description="City for the hotspot if available")
    count: int = Field(..., description="Number of occurrences for the hotspot")


class TripRecordHourCount(BaseModel):
    hour: int = Field(..., description="Hour of day (0-23) for pickup activity")
    count: int = Field(..., description="Number of pickups during the hour")


class TripRecordCsvPair(BaseModel):
    trip_id: int = Field(..., description="Unique identifier for the trip record")
    pickup_sequence: int = Field(..., description="Sequence number for the pickup event")
    drop_sequence: int = Field(..., description="Sequence number for the drop event")
    pick_time: time = Field(..., description="Scheduled pickup time")
    drop_time: time = Field(..., description="Scheduled drop time")
    pickup_address: str = Field(..., description="Pickup street address")
    pickup_city: Optional[str] = Field(None, description="Pickup city if derivable")
    drop_address: str = Field(..., description="Drop street address")
    drop_city: Optional[str] = Field(None, description="Drop city if derivable")
    passengers_on_board: int = Field(..., description="Passengers on board for the segment")
    trip_id_return: Optional[int] = Field(None, description="Linked return trip identifier, if present")
    return_pick_time: Optional[time] = Field(None, description="Pickup time for the return trip, if linked")
    duration_minutes: float = Field(..., description="Minutes from pickup to drop, wrapped across midnight if needed")
    return_gap_minutes: Optional[float] = Field(
        None, description="Minutes between drop and the start of the return trip"
    )
    outbound_duration_minutes: Optional[float] = Field(
        None, description="Outbound duration captured in the source CSV (minutes)"
    )
    route_polyline: Optional[str] = Field(None, description="Google Maps overview polyline for the trip")
    route_distance_meters: Optional[int] = Field(None, description="Route distance in meters")
    route_duration_seconds: Optional[int] = Field(None, description="Route duration in seconds")
    route_summary: Optional[str] = Field(None, description="Primary road/summary from Google Directions")


class TripRecordCsvLeg(BaseModel):
    """A single leg (outbound or return) of a trip pair."""
    trip_id: int = Field(..., description="Unique identifier for the trip record")
    pickup_sequence: int = Field(..., description="Sequence number for the pickup event")
    drop_sequence: int = Field(..., description="Sequence number for the drop event")
    pick_time: time = Field(..., description="Scheduled pickup time")
    drop_time: time = Field(..., description="Scheduled drop time")
    pickup_address: str = Field(..., description="Pickup street address")
    pickup_city: Optional[str] = Field(None, description="Pickup city if derivable")
    drop_address: str = Field(..., description="Drop street address")
    drop_city: Optional[str] = Field(None, description="Drop city if derivable")
    passengers_on_board: int = Field(..., description="Passengers on board for the segment")
    duration_minutes: float = Field(..., description="Minutes from pickup to drop")
    route_polyline: Optional[str] = Field(None, description="Google Maps overview polyline for the trip")
    route_distance_meters: Optional[int] = Field(None, description="Route distance in meters")
    route_duration_seconds: Optional[int] = Field(None, description="Route duration in seconds")
    route_summary: Optional[str] = Field(None, description="Primary road/summary from Google Directions")


class TripRecordCsvPairGrouped(BaseModel):
    """A grouped trip pair containing outbound and optional return legs."""
    outbound: TripRecordCsvLeg = Field(..., description="The outbound leg of the trip pair")
    return_leg: Optional[TripRecordCsvLeg] = Field(None, description="The return leg of the trip pair, if linked")
    gap_minutes: Optional[float] = Field(
        None, description="Minutes between outbound drop and return pickup"
    )
    round_trip_duration_minutes: Optional[float] = Field(
        None, description="Total duration from outbound pickup to return drop"
    )
    is_round_trip: bool = Field(..., description="Whether this pair has a linked return trip")


class TripRecordCsvStats(BaseModel):
    total_records: int = Field(..., description="Total CSV rows ingested")
    with_return_count: int = Field(..., description="Rows that reference a return trip present in the data set")
    pct_with_return: float = Field(..., description="Percentage of rows with a linked return trip")
    avg_duration_minutes: float = Field(..., description="Average pickup-to-drop duration in minutes")
    median_duration_minutes: float = Field(..., description="Median pickup-to-drop duration in minutes")
    p90_duration_minutes: float = Field(..., description="90th percentile pickup-to-drop duration in minutes")
    avg_return_gap_minutes: Optional[float] = Field(
        None, description="Average gap between outbound drop and linked return pickup"
    )
    earliest_pick_time: Optional[time] = Field(None, description="Earliest pickup time in the data set")
    latest_drop_time: Optional[time] = Field(None, description="Latest drop time in the data set")
    top_pickup_hotspots: List[TripRecordHotspot] = Field(..., description="Top pickup addresses")
    top_drop_hotspots: List[TripRecordHotspot] = Field(..., description="Top drop addresses")
    busiest_pick_hours: List[TripRecordHourCount] = Field(..., description="Pickup counts by hour")
