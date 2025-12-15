"""Aggregate router registration."""
from __future__ import annotations

from fastapi import APIRouter, FastAPI

from app.core.config import settings
from app.api.routers import health, providers, trip_records


def _normalise_prefix(prefix: str) -> str:
    """Return a router prefix normalised for FastAPI include_router."""
    cleaned = (prefix or "").strip()
    if cleaned in {"", "/"}:
        return ""
    if not cleaned.startswith("/"):
        cleaned = f"/{cleaned}"
    return cleaned.rstrip("/")


def create_api_router() -> APIRouter:
    router = APIRouter()
    router.include_router(health.router)
    router.include_router(
        providers.router,
        prefix=_normalise_prefix(settings.providers_api_prefix),
    )
    router.include_router(
        trip_records.router,
        prefix=_normalise_prefix(settings.providers_api_prefix),
    )
    return router


def register_routes(app: FastAPI) -> None:
    app.include_router(create_api_router())
