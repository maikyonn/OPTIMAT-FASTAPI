# OPTIMAT Provider FastAPI Service

Backend service that exposes the provider and transportation data APIs consumed by the OPTIMAT frontend. Chat and LLM processing continue to run in the dedicated `OPTIMAT-CHATAPI` project.

## Features

- `providers/` – catalogue, filtering, geocoding (mocked for now), service-zone lookup (mount at `/` for `api-providers.optimat.us` or override via `PROVIDERS_API_PREFIX`)
- `providers/map` – GeoJSON feed for the map UI
- `providers/search` – lightweight provider lookup used by other services
- `tri-delta-transit/trips` – historical Tri Delta Transit trip records
- Health probe endpoint at `/health`
- Shared Aurora PostgreSQL access using async connection pools
- Configurable via environment variables managed by `pydantic-settings`

## Getting Started

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # populate with Aurora and AWS credentials
uvicorn app.main:app --reload
```

### Running Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Environment Variables

Key settings (see `app/core/config.py` for the full list):

- `DATABASE_URL` – Aurora writer connection string
- `READER_DATABASE_URL` – optional reader endpoint
- `GOOGLE_MAPS_API_KEY` – required for Google Maps Geocoding API requests
- `PROVIDERS_API_PREFIX` – optional path prefix (set `/` in production when using `api-providers.optimat.us`)

## Development Notes

- Geocoding endpoint is currently mocked – addresses produce deterministic pseudo coordinates.
- Public transit enrichment still uses the Heroku-based API leveraged by the legacy system.
- Geocoding endpoint is mocked here; the live chat service continues to call the dedicated chat API.
- Geocoding endpoint now uses the Google Places API. Ensure your API key allows server-side requests (the geocoding test skips automatically if the key is still referrer-locked).
