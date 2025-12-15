"""Trip record pair endpoints."""
from __future__ import annotations

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Query

from app.schemas.transit import (
    TripRecordCsvPair,
    TripRecordCsvPairGrouped,
    TripRecordCsvStats,
    TripRecordPair,
    TripRecordPairSummary,
)
from app.services.trip_records import (
    list_trip_record_pair_summaries,
    list_trip_record_pairs,
    list_csv_trip_record_pairs,
    list_csv_trip_record_pairs_grouped,
    trip_record_csv_stats,
)

router = APIRouter(prefix="/trip-records", tags=["trip-records"])


@router.get("/pairs", response_model=List[TripRecordPair])
async def trip_record_pairs(
    service_date: Optional[date] = Query(
        default=None,
        description="Optional service date (YYYY-MM-DD) to filter the trip pair results.",
    )
) -> List[TripRecordPair]:
    """Return the list of paired trip records, optionally filtered by date."""
    pairs = await list_trip_record_pairs(service_date=service_date)
    return [TripRecordPair(**pair) for pair in pairs]


@router.get("/pair-summaries", response_model=List[TripRecordPairSummary])
async def trip_record_pair_summaries() -> List[TripRecordPairSummary]:
    """Return per-day summary statistics for trip record pairs."""
    summaries = await list_trip_record_pair_summaries()
    return [TripRecordPairSummary(**summary) for summary in summaries]


@router.get("/csv/pairs", response_model=List[TripRecordCsvPair])
async def csv_trip_record_pairs() -> List[TripRecordCsvPair]:
    """Return enriched trip records sourced from the uploaded CSV table."""
    records = await list_csv_trip_record_pairs()
    return [TripRecordCsvPair(**record) for record in records]


@router.get("/csv/pairs-grouped", response_model=List[TripRecordCsvPairGrouped])
async def csv_trip_record_pairs_grouped() -> List[TripRecordCsvPairGrouped]:
    """Return grouped trip pairs with outbound and return legs combined."""
    records = await list_csv_trip_record_pairs_grouped()
    return [TripRecordCsvPairGrouped(**record) for record in records]


@router.get("/csv/stats", response_model=TripRecordCsvStats)
async def csv_trip_record_stats() -> TripRecordCsvStats:
    """Return summary statistics for the CSV-backed trip records."""
    stats = await trip_record_csv_stats()
    return TripRecordCsvStats(**stats)
