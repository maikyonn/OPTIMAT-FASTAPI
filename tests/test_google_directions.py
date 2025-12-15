"""Integration test for Google Directions endpoint."""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.skipif(
    not os.getenv("GOOGLE_MAPS_API_KEY"),
    reason="GOOGLE_MAPS_API_KEY not set; skipping Google Directions test",
)
def test_google_directions_endpoint_returns_route():
    payload = {
        "origin": "Antioch BART Station, Antioch, CA",
        "destination": "Pittsburg BART, Pittsburg, CA",
    }

    with TestClient(app) as client:
        response = client.post("/providers/routes/google-directions", json=payload)

    assert response.status_code == 200
    data = response.json()
    if not data.get("success"):
        pytest.skip(
            f"Google Directions API unavailable in test environment: {data.get('message')}"
        )

    assert data["polyline"]
    assert data["duration_seconds"] is not None


@pytest.mark.skipif(
    not os.getenv("GOOGLE_MAPS_API_KEY"),
    reason="GOOGLE_MAPS_API_KEY not set; skipping Google Directions test",
)
def test_google_transit_directions_endpoint_returns_route():
    payload = {
        "origin": "Antioch BART Station, Antioch, CA",
        "destination": "Pittsburg BART, Pittsburg, CA",
    }

    with TestClient(app) as client:
        response = client.post("/providers/routes/google-directions/transit", json=payload)

    assert response.status_code == 200
    data = response.json()
    if not data.get("success"):
        pytest.skip(
            f"Google Directions transit API unavailable in test environment: {data.get('message')}"
        )

    assert data["polyline"]
    assert data["duration_seconds"] is not None
