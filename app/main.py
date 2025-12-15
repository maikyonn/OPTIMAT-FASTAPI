"""FastAPI application entry point."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import register_routes
from app.core.config import settings
from app.core.events import create_shutdown_handler, create_startup_handler


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.debug)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_origin_regex=settings.allowed_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_routes(app)

    app.add_event_handler("startup", create_startup_handler(app))
    app.add_event_handler("shutdown", create_shutdown_handler(app))
    return app


app = create_app()
