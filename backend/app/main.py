from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models  # noqa: F401  # ensure all ORM models are registered on Base.metadata
from app.api.routes.alerts import alerts_router, locations_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat import router as chat_router
from app.api.routes.weather import router as weather_router
from app.core.config import settings
from app.core.database import Base, engine
from app.services.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize database tables (when enabled) and background alert scheduler."""
    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description="Intelligent Conversational AI-Based System for Weather Forecasting, Real-Time Alerts, and Climate Information",
    version="0.5.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(weather_router)
app.include_router(chat_router)
app.include_router(locations_router)
app.include_router(alerts_router)


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "service": f"{settings.APP_NAME} API"}
