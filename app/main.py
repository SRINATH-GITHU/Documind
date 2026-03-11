from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as aioredis
from sqlalchemy import text

from app.config import get_settings
from app.core.logging import setup_logging
from app.db.base import engine
from app.api.v1 import auth

settings = get_settings()
setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    from app.core.logging import get_logger
    logger = get_logger(__name__)
    logger.info("documind_starting", env=settings.app_env)
    yield
    # Shutdown
    await engine.dispose()
    logger.info("documind_stopped")


app = FastAPI(
    title="DocuMind API",
    description="Production-grade AI Document Intelligence API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix="/api/v1")


@app.get("/health", tags=["System"])
async def health_check():
    checks = {}

    # Check database
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"

    # Check Redis
    try:
        r = aioredis.from_url(settings.redis_url)
        await r.ping()
        await r.aclose()
        checks["redis"] = "healthy"
    except Exception as e:
        checks["redis"] = f"unhealthy: {str(e)}"

    all_healthy = all("unhealthy" not in v for v in checks.values())

    return {
        "status": "healthy" if all_healthy else "degraded",
        "version": "0.1.0",
        "env": settings.app_env,
        "checks": checks,
    }