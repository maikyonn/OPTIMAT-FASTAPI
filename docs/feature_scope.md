# OPTIMAT FastAPI Feature Scope

This document maps the required functionality for the provider/data backend that supports the OPTIMAT frontend. Chat and LLM processing remain hosted in the existing `OPTIMAT-CHATAPI` service.

## Provider & Transportation Data

The frontend calls the provider API (expected to be co-hosted on the new FastAPI service) via these endpoints:

- `GET /providers` – full provider catalog (used by provider list panel).
- `POST /providers/filter` – origin/destination + filters → matches (Chat + Map).
- `GET /providers/geocode?address=` – forward geocoding for ping placement.
- `GET /providers/{provider_id}/service-zone` – lazy load service zones.
- `GET /providers/map` – map data (linked from landing page).
- `GET /providers/search?q=` – provider lookup for the `get_provider_info` tool.
- `GET /tri-delta-transit/trips` – historical trip records for Tri Delta Transit.

### Filter payload fields
- `source_address`, `destination_address` (required)
- `provider_type`, `routing_type`, `schedule_type`, `planning_type`
- `eligibility_req`, `provider_org`, `provider_name__contains`
- `is_operating`, `has_service_zone`

### Provider response fields consumed by UI
- Identity: `provider_id`, `provider_name`, `provider_org`
- Classification: `provider_type`, `routing_type`, `schedule_type`, `planning_type`, `eligibility_req`
- Contact: `booking` (JSON with phone), `website`, `phone`, `email`
- Operations: `service_hours` (JSON), `service_zone` (GeoJSON), `is_operating`, `has_service_zone`
- Location metadata: `latitude`, `longitude`

## Database Inventory (Aurora PostgreSQL / Schema `optimat`)
- `providers` (core provider metadata, includes service zones)
- `find_providers_calls`, `search_addresses_calls`, `get_provider_info_calls` (referenced by chat service; kept here for completeness)

All queries must use the Aurora connection details from `aurora-connection-info.txt` (writer + reader endpoints, `postgres` user).

## External Integrations
- **Geocoding**: Google Places (`places:searchText`) for address lookups.
- **Public Transit routing**: `https://optimat-public-routing-d6661503e067.herokuapp.com/public-routing` (optional enrichment for provider filter results).
- **SMS**: Twilio webhook ingest (no outbound in scope).

These capabilities must be maintained when consolidating into the new FastAPI project.
