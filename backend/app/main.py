"""FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    agents,
    audit,
    auth,
    health,
    incidents,
    rag,
    reports,
    reviews,
    settings as settings_routes,
    sops,
    users,
)
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger


def create_app(app_settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = app_settings or get_settings()
    configure_logging(resolved_settings.log_level)
    logger = get_logger(__name__)

    application = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(users.router)
    application.include_router(settings_routes.router)
    application.include_router(audit.router)
    application.include_router(reports.router)
    application.include_router(sops.router)
    application.include_router(sops.versions_router)
    application.include_router(sops.references_router)
    application.include_router(incidents.router)
    application.include_router(reviews.router)
    application.include_router(agents.router)
    application.include_router(rag.router)

    logger.info(
        "FastAPI application initialized",
        extra={
            "extra_data": {
                "environment": resolved_settings.app_env,
                "llm_provider": resolved_settings.llm_provider,
            }
        },
    )
    return application


app = create_app()
