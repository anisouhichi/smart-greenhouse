"""FastAPI Application Entry Point for Smart Greenhouse Digital Twin."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, FileResponse

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.api.v1.router import api_router
from backend.app.services.greenhouse_service import get_greenhouse_service


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for initialization and graceful teardown."""
    logger.info(
        "Starting %s [v%s] in %s environment (Transport: %s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.APP_ENV,
        settings.DEVICE_TRANSPORT_MODE,
    )
    service = get_greenhouse_service()
    await service.transport.start()
    yield
    await service.transport.stop()
    service.repository.close()
    logger.info("Shutting down %s gracefully...", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Production-grade Digital Twin, Autonomous Hysteresis Control Arbiter, "
        "and ML Inference Engine for the Smart Greenhouse AIoT Platform."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# Cross-Origin Resource Sharing (CORS) Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(api_router)

# Mount Frontend static distribution if present
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """Serve Single Page Application (SPA) index.html for client-side routing."""
        file_path = FRONTEND_DIST / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    async def root_redirect() -> RedirectResponse:
        """Redirect root path to interactive Swagger OpenAPI documentation."""
        return RedirectResponse(url="/docs")
