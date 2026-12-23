"""FastAPI application factory and middleware."""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ..config import get_settings
from .routers import approvals, health, incidents, notifications, servers, simulator, stats

_LOG = logging.getLogger("opsagent.api")


def create_app() -> FastAPI:
    """Build the FastAPI app with CORS, logging, optional API key, and routers."""
    settings = get_settings()
    application = FastAPI(title="Cassandra Ops Agent API")

    @application.middleware("http")
    async def log_and_authenticate(request: Request, call_next):
        start = time.perf_counter()
        path = request.url.path
        requires_key = bool(settings.api_key) and path.startswith("/api") and path != "/api/health"
        if requires_key and request.headers.get("X-API-Key") != settings.api_key:
            response = JSONResponse(
                status_code=401,
                content={"detail": "invalid or missing API key"},
            )
        else:
            response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        _LOG.info("%s %s %d %.1fms", request.method, path, response.status_code, elapsed_ms)
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["X-API-Key", "Content-Type"],
    )

    application.include_router(health.router, prefix="/api")
    application.include_router(servers.router, prefix="/api")
    application.include_router(incidents.router, prefix="/api")
    application.include_router(approvals.router, prefix="/api")
    application.include_router(simulator.router, prefix="/api")
    application.include_router(stats.router, prefix="/api")
    application.include_router(notifications.router, prefix="/api")
    return application


app = create_app()
