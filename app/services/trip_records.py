"""Trip record analysis services for paired routes."""
from __future__ import annotations

from collections import Counter, defaultdict
import math
from datetime import date, time
from typing import Any, Dict, Iterable, List, Optional, Tuple

from asyncpg import Record

from app.db.session import get_connection
from app.services.directions import get_directions

PAIR_STOP_TYPES = {"LYARD", "RYARD"}


def _time_to_seconds(value: Optional[time]) -> Optional[int]:
    if value is None:
        return None
    return value.hour * 3600 + value.minute * 60 + value.second


def _diff_seconds(start: Optional[int], end: Optional[int]) -> Optional[int]:
    if start is None or end is None:
        return None
    delta = end - start
    if delta < 0:
        delta += 24 * 3600
    return delta


def _seconds_to_minutes(value: Optional[int]) -> Optional[float]:
    if value is None:
        return None
    return round(value / 60.0, 2)


def _interval_to_minutes(value: Any) -> Optional[float]:
    if value is None:
        return None
    if hasattr(value, "total_seconds"):
        return round(value.total_seconds() / 60.0, 2)
    if isinstance(value, time):
        return round((value.hour * 3600 + value.minute * 60 + value.second) / 60.0, 2)
    if isinstance(value, str):
        parts = value.strip().split(":")
        if len(parts) >= 2:
            try:
                h, m, s = (int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)
                return round((h * 3600 + m * 60 + s) / 60.0, 2)
            except ValueError:
                return None
    return None
    return None


def _event_start(row: Record) -> Optional[int]:
    return _time_to_seconds(row["arrival_time"]) or _time_to_seconds(row["departure_time"])


def _event_end(row: Record) -> Optional[int]:
    return _time_to_seconds(row["departure_time"]) or _time_to_seconds(row["arrival_time"])


def _group_records(records: Iterable[Record]) -> Dict[Tuple[date, str], List[Record]]:
    grouped: Dict[Tuple[date, str], List[Record]] = defaultdict(list)
    for record in records:
        trip_id = record["trip_id"]
        if trip_id is None or trip_id == "":
            continue
        key = (record["service_date"], trip_id)
        grouped[key].append(record)

    for item in grouped.values():
        item.sort(key=lambda row: row["row_number"])
    return grouped


def _select_first(rows: Iterable[Record], stop_type: str) -> Optional[Record]:
    for row in rows:
        if row["stop_type"] == stop_type:
            return row
    return None


def _select_last(rows: Iterable[Record], stop_type: str) -> Optional[Record]:
    for row in reversed(rows):
        if row["stop_type"] == stop_type:
            return row
    return None


def _select_first_excluding(rows: Iterable[Record], excluded: Iterable[str]) -> Optional[Record]:
    excluded_set = set(excluded)
    for row in rows:
        if row["stop_type"] not in excluded_set:
            return row
    return None


def _select_last_excluding(rows: Iterable[Record], excluded: Iterable[str]) -> Optional[Record]:
    excluded_set = set(excluded)
    for row in reversed(rows):
        if row["stop_type"] not in excluded_set:
            return row
    return None


def _compute_pair_from_rows(service_date: date, trip_id: str, rows: List[Record]) -> Optional[Dict[str, Any]]:
    lyard = _select_first(rows, "LYARD")
    ryard = _select_last(rows, "RYARD")
    if lyard is None or ryard is None:
        return None

    provider_id = next((row["provider_id"] for row in rows if row["provider_id"] is not None), None)
    route = next((row["route"] for row in rows if row["route"]), None)
    vehicle = next((row["vehicle"] for row in rows if row["vehicle"]), None)

    pickup_rows = [row for row in rows if row["stop_type"] == "PICK"]
    drop_rows = [row for row in rows if row["stop_type"] == "DROP"]

    # Ignore trips that have no recorded service stops; these surface as empty cards in the UI.
    if len(pickup_rows) == 0 and len(drop_rows) == 0:
        return None

    first_pick = pickup_rows[0] if pickup_rows else None
    last_drop = drop_rows[-1] if drop_rows else None

    first_service = _select_first_excluding(rows, PAIR_STOP_TYPES)
    last_service = _select_last_excluding(rows, PAIR_STOP_TYPES)

    lyard_time = lyard["departure_time"] or lyard["arrival_time"]
    ryard_time = ryard["arrival_time"] or ryard["departure_time"]

    outbound_seconds = _diff_seconds(_event_end(lyard), _event_start(first_service)) if first_service else None
    inbound_seconds = _diff_seconds(_event_end(last_service), _event_start(ryard)) if last_service else None

    activity_start_row = first_pick or first_service
    activity_end_row = last_drop or last_service
    activity_seconds = (
        _diff_seconds(_event_end(activity_start_row), _event_start(activity_end_row))
        if activity_start_row and activity_end_row
        else None
    )

    return {
        "service_date": service_date,
        "trip_id": trip_id,
        "provider_id": provider_id,
        "route": route,
        "vehicle": vehicle,
        "pickup_count": len(pickup_rows),
        "drop_count": len(drop_rows),
        "lyard_time": lyard_time,
        "ryard_time": ryard_time,
        "first_pick_address": first_pick["address1"] if first_pick else None,
        "first_pick_city": first_pick["city"] if first_pick else None,
        "last_drop_address": last_drop["address1"] if last_drop else None,
        "last_drop_city": last_drop["city"] if last_drop else None,
        "outbound_minutes": _seconds_to_minutes(outbound_seconds),
        "inbound_minutes": _seconds_to_minutes(inbound_seconds),
        "activity_minutes": _seconds_to_minutes(activity_seconds),
    }


def _compute_trip_pairs(records: Iterable[Record]) -> List[Dict[str, Any]]:
    pairs: List[Dict[str, Any]] = []
    grouped = _group_records(records)
    for (service_date, trip_id), rows in grouped.items():
        pair = _compute_pair_from_rows(service_date, trip_id, rows)
        if pair is not None:
            pairs.append(pair)

    pairs.sort(key=lambda item: (item["service_date"], item["trip_id"]))
    return pairs


async def _fetch_trip_records(service_date: Optional[date] = None) -> List[Record]:
    filters: List[str] = ["trip_id IS NOT NULL"]
    params: List[Any] = []

    if service_date is not None:
        filters.append("service_date = $1")
        params.append(service_date)

    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
    query = f"""
        SELECT
            row_number,
            service_date,
            trip_id,
            provider_id,
            route,
            vehicle,
            stop_type,
            arrival_time,
            departure_time,
            address1,
            city
        FROM optimat.demand_response_manifest_review
        {where_clause}
        ORDER BY service_date, trip_id, row_number
    """

    async with get_connection(read_only=True) as conn:
        records = await conn.fetch(query, *params)
    return records


async def list_trip_record_pairs(service_date: Optional[date] = None) -> List[Dict[str, Any]]:
    """Return trip record pairs, optionally filtered by service date."""
    records = await _fetch_trip_records(service_date=service_date)
    return _compute_trip_pairs(records)


def _split_address(address: Optional[str]) -> tuple[str, Optional[str], Optional[str]]:
    if not address:
        return "", None, None
    parts = [part.strip() for part in address.split(",")]
    if len(parts) >= 3:
        return parts[0], parts[1], parts[2]
    if len(parts) == 2:
        return parts[0], parts[1], None
    return address, None, None


def _percentile(values: List[float], percentile: float) -> Optional[float]:
    if not values:
        return None
    sorted_values = sorted(values)
    k = (len(sorted_values) - 1) * percentile
    lower = math.floor(k)
    upper = math.ceil(k)
    if lower == upper:
        return round(sorted_values[int(k)], 2)
    lower_value = sorted_values[lower]
    upper_value = sorted_values[upper]
    return round(lower_value + (upper_value - lower_value) * (k - lower), 2)


def _build_leg(row: Record, pickup_address: str, pickup_city: Optional[str],
                drop_address: str, drop_city: Optional[str],
                duration_minutes: float, route_polyline: Optional[str],
                route_distance: Optional[int], route_duration: Optional[int],
                route_summary: Optional[str]) -> Dict[str, Any]:
    """Build a single trip leg dictionary."""
    return {
        "trip_id": int(row["trip_id"]),
        "pickup_sequence": int(row["no_pk"]),
        "drop_sequence": int(row["no_dp"]),
        "pick_time": row["pick_time"],
        "drop_time": row["drop_time"],
        "pickup_address": pickup_address,
        "pickup_city": pickup_city,
        "drop_address": drop_address,
        "drop_city": drop_city,
        "passengers_on_board": int(row["psg_on_brd"]),
        "duration_minutes": duration_minutes,
        "route_polyline": route_polyline,
        "route_distance_meters": route_distance if route_distance is not None else 0,
        "route_duration_seconds": route_duration if route_duration is not None else 0,
        "route_summary": route_summary,
    }


async def list_csv_trip_record_pairs() -> List[Dict[str, Any]]:
    """Return enriched trip records from the uploaded CSV table."""
    query = """
        SELECT
            no_pk,
            no_dp,
            trip_id,
            pick_time,
            addr_pk,
            drop_time,
            addr_dp,
            no_return,
            psg_on_brd,
            trip_id_return,
            outgo_dura,
            google_maps_route,
            google_route_distance_m,
            google_route_duration_s,
            google_route_summary
        FROM optimat.trip_record_pairs_raw
        ORDER BY pick_time
    """

    async with get_connection(read_only=False) as conn:
        rows = await conn.fetch(query)

    pick_lookup: Dict[int, time] = {
        int(row["trip_id"]): row["pick_time"] for row in rows if row["trip_id"] is not None
    }

    records: List[Dict[str, Any]] = []
    for row in rows:
        pick_seconds = _time_to_seconds(row["pick_time"])
        drop_seconds = _time_to_seconds(row["drop_time"])
        duration_minutes = _seconds_to_minutes(_diff_seconds(pick_seconds, drop_seconds)) or 0.0

        return_pick_time = None
        return_gap_minutes = None
        trip_id_return = row["trip_id_return"]
        if trip_id_return is not None and trip_id_return >= 0:
            return_pick_time = pick_lookup.get(int(trip_id_return))
            if return_pick_time:
                return_gap_minutes = _seconds_to_minutes(
                    _diff_seconds(_time_to_seconds(row["drop_time"]), _time_to_seconds(return_pick_time))
                )

        pickup_address, pickup_city, _pickup_state = _split_address(row["addr_pk"])
        drop_address, drop_city, _drop_state = _split_address(row["addr_dp"])

        route_polyline = row.get("google_maps_route")
        route_distance = row.get("google_route_distance_m")
        route_duration = row.get("google_route_duration_s")
        route_summary = row.get("google_route_summary")

        if route_polyline is None and pickup_address and drop_address:
            # Fetch and cache driving route
            origin = pickup_address if not pickup_city else f"{pickup_address}, {pickup_city}"
            destination = drop_address if not drop_city else f"{drop_address}, {drop_city}"
            route = await get_directions(origin, destination)
            if route.success and route.polyline:
                route_polyline = route.polyline
                route_distance = route.distance_meters
                route_duration = route.duration_seconds
                route_summary = route.summary
                await conn.execute(
                    """
                    UPDATE optimat.trip_record_pairs_raw
                    SET google_maps_route = $1,
                        google_route_distance_m = $2,
                        google_route_duration_s = $3,
                        google_route_summary = $4
                    WHERE trip_id = $5
                    """,
                    route_polyline,
                    route_distance,
                    route_duration,
                    route_summary,
                    int(row["trip_id"]),
                )

        records.append(
            {
                "trip_id": int(row["trip_id"]),
                "pickup_sequence": int(row["no_pk"]),
                "drop_sequence": int(row["no_dp"]),
                "pick_time": row["pick_time"],
                "drop_time": row["drop_time"],
                "pickup_address": pickup_address,
                "pickup_city": pickup_city,
                "drop_address": drop_address,
                "drop_city": drop_city,
                "passengers_on_board": int(row["psg_on_brd"]),
                "trip_id_return": int(trip_id_return) if trip_id_return is not None and trip_id_return >= 0 else None,
                "return_pick_time": return_pick_time,
                "duration_minutes": duration_minutes,
                "return_gap_minutes": return_gap_minutes,
                "outbound_duration_minutes": _interval_to_minutes(row["outgo_dura"]),
                "route_polyline": route_polyline,
                "route_distance_meters": route_distance if route_distance is not None else 0,
                "route_duration_seconds": route_duration if route_duration is not None else 0,
                "route_summary": route_summary,
            }
        )

    return records


async def list_csv_trip_record_pairs_grouped() -> List[Dict[str, Any]]:
    """Return grouped trip pairs with outbound and return legs."""
    query = """
        SELECT
            no_pk,
            no_dp,
            trip_id,
            pick_time,
            addr_pk,
            drop_time,
            addr_dp,
            no_return,
            psg_on_brd,
            trip_id_return,
            outgo_dura,
            google_maps_route,
            google_route_distance_m,
            google_route_duration_s,
            google_route_summary
        FROM optimat.trip_record_pairs_raw
        ORDER BY pick_time
    """

    async with get_connection(read_only=False) as conn:
        rows = await conn.fetch(query)

    # Build lookup by trip_id for quick access
    trip_lookup: Dict[int, Record] = {
        int(row["trip_id"]): row for row in rows if row["trip_id"] is not None
    }

    # Track which trip_ids have been used as return legs (to avoid duplicates)
    used_as_return: set[int] = set()

    # First pass: identify all return trip IDs
    for row in rows:
        trip_id_return = row["trip_id_return"]
        if trip_id_return is not None and trip_id_return > 0:
            used_as_return.add(int(trip_id_return))

    grouped_pairs: List[Dict[str, Any]] = []

    for row in rows:
        trip_id = int(row["trip_id"])

        # Skip if this trip is used as a return leg (it will be included with its outbound)
        if trip_id in used_as_return:
            continue

        # Build outbound leg
        pick_seconds = _time_to_seconds(row["pick_time"])
        drop_seconds = _time_to_seconds(row["drop_time"])
        duration_minutes = _seconds_to_minutes(_diff_seconds(pick_seconds, drop_seconds)) or 0.0

        pickup_address, pickup_city, _ = _split_address(row["addr_pk"])
        drop_address, drop_city, _ = _split_address(row["addr_dp"])

        route_polyline = row.get("google_maps_route")
        route_distance = row.get("google_route_distance_m")
        route_duration = row.get("google_route_duration_s")
        route_summary = row.get("google_route_summary")

        outbound_leg = _build_leg(
            row, pickup_address, pickup_city, drop_address, drop_city,
            duration_minutes, route_polyline, route_distance, route_duration, route_summary
        )

        # Check for return leg
        trip_id_return = row["trip_id_return"]
        return_leg = None
        gap_minutes = None
        round_trip_duration = None
        is_round_trip = False

        if trip_id_return is not None and trip_id_return > 0:
            return_row = trip_lookup.get(int(trip_id_return))
            if return_row is not None:
                is_round_trip = True

                # Build return leg
                return_pick_seconds = _time_to_seconds(return_row["pick_time"])
                return_drop_seconds = _time_to_seconds(return_row["drop_time"])
                return_duration = _seconds_to_minutes(_diff_seconds(return_pick_seconds, return_drop_seconds)) or 0.0

                return_pickup_addr, return_pickup_city, _ = _split_address(return_row["addr_pk"])
                return_drop_addr, return_drop_city, _ = _split_address(return_row["addr_dp"])

                return_polyline = return_row.get("google_maps_route")
                return_distance = return_row.get("google_route_distance_m")
                return_route_duration = return_row.get("google_route_duration_s")
                return_route_summary = return_row.get("google_route_summary")

                return_leg = _build_leg(
                    return_row, return_pickup_addr, return_pickup_city,
                    return_drop_addr, return_drop_city, return_duration,
                    return_polyline, return_distance, return_route_duration, return_route_summary
                )

                # Calculate gap between outbound drop and return pickup
                gap_minutes = _seconds_to_minutes(
                    _diff_seconds(drop_seconds, return_pick_seconds)
                )

                # Calculate round trip duration (outbound pickup to return drop)
                round_trip_duration = _seconds_to_minutes(
                    _diff_seconds(pick_seconds, return_drop_seconds)
                )

        grouped_pairs.append({
            "outbound": outbound_leg,
            "return_leg": return_leg,
            "gap_minutes": gap_minutes,
            "round_trip_duration_minutes": round_trip_duration,
            "is_round_trip": is_round_trip,
        })

    return grouped_pairs


async def trip_record_csv_stats() -> Dict[str, Any]:
    """Compute summary statistics for the CSV-backed trip records."""
    records = await list_csv_trip_record_pairs()
    if not records:
        return {
            "total_records": 0,
            "with_return_count": 0,
            "pct_with_return": 0.0,
            "avg_duration_minutes": 0.0,
            "median_duration_minutes": 0.0,
            "p90_duration_minutes": 0.0,
            "avg_return_gap_minutes": None,
            "earliest_pick_time": None,
            "latest_drop_time": None,
            "top_pickup_hotspots": [],
            "top_drop_hotspots": [],
            "busiest_pick_hours": [],
        }

    durations = [record["duration_minutes"] for record in records if record["duration_minutes"] is not None]
    with_return = [record for record in records if record["trip_id_return"] is not None]
    return_gaps = [record["return_gap_minutes"] for record in records if record["return_gap_minutes"] is not None]

    pickup_hotspots = Counter((record["pickup_address"], record["pickup_city"]) for record in records)
    drop_hotspots = Counter((record["drop_address"], record["drop_city"]) for record in records)
    pick_hours = Counter(
        row["pick_time"].hour for row in records if row.get("pick_time") is not None
    )

    def _avg(values: List[float]) -> Optional[float]:
        if not values:
            return None
        return round(sum(values) / len(values), 2)

    def _top_hotspots(counter: Counter) -> List[Dict[str, Any]]:
        return [
            {"label": label, "city": city, "count": count}
            for (label, city), count in counter.most_common(5)
        ]

    busiest_pick_hours = [
        {"hour": hour, "count": count}
        for hour, count in sorted(pick_hours.items(), key=lambda item: (-item[1], item[0]))
    ]

    earliest_pick = min((row["pick_time"] for row in records if row.get("pick_time")), default=None)
    latest_drop = max((row["drop_time"] for row in records if row.get("drop_time")), default=None)

    return {
        "total_records": len(records),
        "with_return_count": len(with_return),
        "pct_with_return": round((len(with_return) / len(records)) * 100.0, 1),
        "avg_duration_minutes": _avg(durations) or 0.0,
        "median_duration_minutes": _percentile(durations, 0.5) or 0.0,
        "p90_duration_minutes": _percentile(durations, 0.9) or 0.0,
        "avg_return_gap_minutes": _avg(return_gaps),
        "earliest_pick_time": earliest_pick,
        "latest_drop_time": latest_drop,
        "top_pickup_hotspots": _top_hotspots(pickup_hotspots),
        "top_drop_hotspots": _top_hotspots(drop_hotspots),
        "busiest_pick_hours": busiest_pick_hours,
    }


async def list_trip_record_pair_summaries() -> List[Dict[str, Any]]:
    """Return per-day summaries for trip record pairs."""
    pairs = await list_trip_record_pairs()
    per_date: Dict[date, List[Dict[str, Any]]] = defaultdict(list)
    for pair in pairs:
        per_date[pair["service_date"]].append(pair)

    summaries: List[Dict[str, Any]] = []
    for service_date, items in sorted(per_date.items()):
        def average(key: str) -> Optional[float]:
            values = [value for value in (item[key] for item in items) if value is not None]
            if not values:
                return None
            return round(sum(values) / len(values), 2)

        summaries.append(
            {
                "service_date": service_date,
                "pair_count": len(items),
                "average_outbound_minutes": average("outbound_minutes"),
                "average_inbound_minutes": average("inbound_minutes"),
                "average_activity_minutes": average("activity_minutes"),
            }
        )

    return summaries
