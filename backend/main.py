"""
IGNIS 360 AI — FastAPI application entry point.

Starts the API, configures CORS for the Vite frontend, exposes a health
check, and installs consistent logging and error handling.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Allow `uvicorn backend.main:app` from the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.database import init_db
from backend.api.ignis import (
    recover_interrupted_simulations,
    router as ignis_router,
    shutdown_simulations,
    websocket_router as ignis_websocket_router,
)
from backend.api.wildtrace import (
    router as wildtrace_router,
    websocket_router as wildtrace_websocket_router,
)
from backend.api.discovery import router as discovery_router
from backend.api.agents import router as agents_router
from backend.api.ml import recover_interrupted_training_runs, router as ml_router
from backend.api.datasets import router as datasets_router

logger = logging.getLogger("ignis360")


def configure_logging() -> None:
    """Configure process-wide logging from settings.LOG_LEVEL."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def create_app() -> FastAPI:
    """Build and return the FastAPI application.

    Returns:
        Configured FastAPI instance with CORS, health route, and handlers.
    """
    configure_logging()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        """Initialize directories and SQLite when the API process starts."""
        logger.info("Starting %s — %s", settings.project_name, settings.tagline)
        init_db()
        recovered_jobs = recover_interrupted_training_runs()
        if recovered_jobs:
            logger.warning("Marked %s interrupted training runs as failed.", recovered_jobs)
        recover_interrupted_simulations()
        yield
        await shutdown_simulations()

    app = FastAPI(
        title=settings.project_name,
        description=f"{settings.tagline} Powered by {settings.powered_by}.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            settings.frontend_url,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(ignis_router)
    app.include_router(ignis_websocket_router)
    app.include_router(wildtrace_router)
    app.include_router(wildtrace_websocket_router)
    app.include_router(discovery_router)
    app.include_router(agents_router)
    app.include_router(ml_router)
    app.include_router(datasets_router)

    @app.get("/api/health")
    def health_check() -> dict:
        """Return service health for load balancers and the frontend.

        Returns:
            JSON payload with status, product identity, and database path.
        """
        return {
            "status": "ok",
            "service": settings.project_name,
            "powered_by": settings.powered_by,
            "tagline": settings.tagline,
            "database": str(settings.database_path),
        }

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Catch unexpected errors and return a safe JSON response.

        Args:
            request: Incoming HTTP request.
            exc: Unhandled exception.

        Returns:
            JSONResponse with HTTP 500 and a generic error message.
        """
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "detail": "An unexpected server error occurred.",
            },
        )

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )
