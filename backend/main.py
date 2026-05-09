from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────
# Startup / shutdown lifecycle
# ──────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: load ML model + init DB on startup."""
    logger.info("Starting Agentic Fraud Investigation System v1.0.0")

    # Initialise database
    try:
        from database import init_db

        init_db()
        logger.info("Database engine initialised.")
    except Exception as exc:
        logger.warning("DB init failed (non-fatal in dev): %s", exc)

    # Load ML model
    ml_service = None
    try:
        from ml.model import FraudModel

        ml_service = FraudModel()
        model_path = settings.ml_model_path
        if Path(model_path).exists():
            ml_service.load(model_path)
            logger.info("ML model loaded from %s", model_path)
        else:
            logger.warning("ML model file not found at %s — service will be degraded", model_path)
    except Exception as exc:
        logger.error("Failed to load ML model: %s", exc)

    # Register ML service with routes
    from api.routes import set_ml_service

    set_ml_service(ml_service)

    yield

    logger.info("Shutting down.")


# ──────────────────────────────────────────────────
# App factory
# ──────────────────────────────────────────────────


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="Two-layer fraud detection: XGBoost ML + LangGraph AI investigator",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from api.routes import router

    app.include_router(router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.environment == "development",
        log_level=settings.log_level.lower(),
    )
