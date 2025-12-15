"""Integration test for Google geocoding."""
from __future__ import annotations

import os

import pytest

from app.services.geocoding import geocode_address

GOOGLE_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")


@pytest.mark.asyncio
async def test_google_geocoding_success():
    if not GOOGLE_API_KEY:
        pytest.skip("GOOGLE_MAPS_API_KEY not set; skipping geocoding integration test")

    response = await geocode_address("1600 Amphitheatre Parkway, Mountain View, CA")
    if not response.success:
        if response.message and "blocked" in response.message.lower():
            pytest.skip("Google API key is restricted; update allowed referrers or IPs to run this test")
        pytest.fail(f"Geocoding failed: {response.message}")

    coords = response.coordinates
    assert coords is not None
    # Coordinates should be near Google's campus (approx 37.422, -122.084)
    assert abs(coords["latitude"] - 37.422) < 0.05
    assert abs(coords["longitude"] + 122.084) < 0.05
