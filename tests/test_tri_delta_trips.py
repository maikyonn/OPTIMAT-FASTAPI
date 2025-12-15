"""Integration tests for Tri Delta Transit trip endpoint."""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings


def test_tri_delta_trip_endpoint_returns_data():
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL not set; skipping Tri Delta trip endpoint test")

    prefix = settings.providers_api_prefix or ""
    if prefix not in {"", "/"}:
        if not prefix.startswith("/"):
            prefix = f"/{prefix}"
        prefix = prefix.rstrip("/")
    else:
        prefix = ""

    endpoint = f"{prefix}/tri-delta-transit/trips" or "/tri-delta-transit/trips"

    with TestClient(app) as client:
        response = client.get(endpoint)

    assert response.status_code == 200
    trips = response.json()
    assert isinstance(trips, list)
    assert len(trips) > 0

    sample = trips[0]
    assert set(sample.keys()).issuperset(
        {
            "trip_id",
            "origin_address",
            "destination_address",
            "duration_hours",
            "origin_latitude",
            "origin_longitude",
        }
    )


def test_tri_delta_routes_endpoint_returns_driving_routes():
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL not set; skipping Tri Delta routes test")

    prefix = settings.providers_api_prefix or ""
    if prefix not in {"", "/"}:
        if not prefix.startswith("/"):
            prefix = f"/{prefix}"
        prefix = prefix.rstrip("/")
    else:
        prefix = ""

    endpoint = f"{prefix}/tri-delta-transit/routes"

    with TestClient(app) as client:
        response = client.get(endpoint, params={"mode": "driving"})

    assert response.status_code == 200
    routes = response.json()
    assert isinstance(routes, list)
    assert len(routes) > 0

    sample = routes[0]
    assert sample["mode"] == "driving"
    assert sample["trip_id"] is not None
    assert sample["polyline"]


def test_tri_delta_routes_endpoint_returns_transit_routes():
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL not set; skipping Tri Delta routes test")

    prefix = settings.providers_api_prefix or ""
    if prefix not in {"", "/"}:
        if not prefix.startswith("/"):
            prefix = f"/{prefix}"
        prefix = prefix.rstrip("/")
    else:
        prefix = ""

    endpoint = f"{prefix}/tri-delta-transit/routes"

    with TestClient(app) as client:
        response = client.get(endpoint, params={"mode": "transit"})

    assert response.status_code == 200
    routes = response.json()
    assert isinstance(routes, list)
    assert len(routes) > 0

    sample = routes[0]
    assert sample["mode"] == "transit"
    assert sample["trip_id"] is not None
    assert sample["polyline"]
