from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db.mongodb import mongo_manager
from app.api.routes.health import router as health_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("multi-agent-orchestra")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Initializes database connections on startup and cleans them up on shutdown.
    """
    logger.info("Starting up Multi-Agent Orchestra Backend...")
    await mongo_manager.connect()
    yield
    logger.info("Shutting down Multi-Agent Orchestra Backend...")
    await mongo_manager.close()


app = FastAPI(
    title="Multi-Agent Orchestra API",
    description="Backend API service for Multi-Agent Orchestra coordination platform",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount health routes
app.include_router(health_router)


@app.get("/")
async def root():
    """Root endpoint providing service information."""
    return {
        "name": "Multi-Agent Orchestra API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "ready": "/health/ready",
    }
