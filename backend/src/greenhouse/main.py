"""FastAPI app factory.

Run via uvicorn's factory mode::

    uvicorn 'greenhouse.main:create_app' --factory --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi import HTTPException

from greenhouse import __version__
from greenhouse.config import Settings, get_settings
from greenhouse.db import create_engine_for, init_db, make_session_factory, seed_default_users
from greenhouse.event_bus import EventBus
from greenhouse.logging_config import configure_logging
from greenhouse.rate_limit import TokenBucket
from greenhouse.routes import (
    actuators,
    agriculture,
    alerts,
    auth,
    export,
    health,
    readings,
    thresholds,
    ws_route,
)
from greenhouse.ws import WebSocketHub

log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a fully wired FastAPI application instance."""
    if settings is None:
        settings = get_settings()

    # In production, refuse unsafe configurations
    if settings.is_production:
        if (
            not settings.jwt_secret_key
            or settings.jwt_secret_key.strip() == "insecure-dev-secret-change-me-before-deploying"
            or len(settings.jwt_secret_key.strip()) < 16
        ):
            raise ValueError(
                "Unsafe production configuration: JWT_SECRET_KEY must be set to a secure, "
                "non-default secret in production."
            )
        if not settings.greenhouse_api_key or not settings.greenhouse_api_key.strip():
            raise ValueError(
                "Unsafe production configuration: GREENHOUSE_API_KEY must be set in production "
                "to secure device ingestion (POST /api/readings)."
            )

    configure_logging(settings.log_level, settings.log_format)

    engine = create_engine_for(settings.database_url)
    init_db(engine)
    seed_default_users(engine, settings)
    session_factory = make_session_factory(engine)

    event_bus = EventBus()
    ws_hub = WebSocketHub(max_connections=settings.max_ws_connections)
    rate_limiter = TokenBucket(settings.ingest_rate_limit_per_second)
    login_rate_limiter = TokenBucket(settings.login_rate_limit_per_second)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        log.info("backend starting", extra={"ctx_version": __version__})
        if settings.jwt_secret_key == "insecure-dev-secret-change-me-before-deploying":
            log.warning("SECURITY WARNING: Using default development JWT_SECRET_KEY. Set a unique, secure JWT_SECRET_KEY in production!")
        if not settings.greenhouse_api_key:
            log.warning("SECURITY NOTICE: GREENHOUSE_API_KEY is unset; device ingestion endpoint POST /api/readings is open to unauthenticated writes.")
        try:
            yield
        finally:
            log.info("backend stopping")
            engine.dispose()

    app = FastAPI(
        title="Agricultural Intelligence Platform",
        version=__version__,
        description="Local-first agricultural IoT monitoring, environmental risk assessment, and crop management.",
        lifespan=lifespan,
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, (HTTPException, StarletteHTTPException, RequestValidationError)):
            raise exc
        log.exception("unhandled server exception on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred."},
        )

    # Shared per-app state, accessible via request.app.state.* in routes.
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.event_bus = event_bus
    app.state.ws_hub = ws_hub
    app.state.rate_limiter = rate_limiter
    app.state.login_rate_limiter = login_rate_limiter
    app.state.start_time = time.time()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(readings.router)
    app.include_router(thresholds.router)
    app.include_router(alerts.router)
    app.include_router(actuators.router)
    app.include_router(export.router)
    app.include_router(ws_route.router)
    app.include_router(agriculture.router)

    return app
