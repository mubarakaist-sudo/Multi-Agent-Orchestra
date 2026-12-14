import logging
import re
from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.mongodb import mongo_manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])
_SENSITIVE_PATTERN = re.compile(r"mongodb(?:\+srv)?://[^\s\"']+|password|secret|errmsg", re.IGNORECASE)


def _safe_health_error(detail: str) -> str:
    """Ensure /health/ready never exposes URIs, credentials, or raw driver error dumps."""
    if not detail or _SENSITIVE_PATTERN.search(detail) or "full error" in detail.lower():
        return "Database service is temporarily unavailable."
    return detail


@router.get("/health", summary="Backend Liveness Probe")
async def liveness_check():
    """
    Liveness probe: Verifies whether the FastAPI server process is running.
    Does not evaluate external dependencies.
    """
    return {
        "status": "ok",
        "service": "multi-agent-orchestra-backend",
        "environment": settings.APP_ENV,
    }


@router.get("/health/ready", summary="MongoDB Readiness Probe")
async def readiness_check():
    """
    Readiness probe: Verifies whether MongoDB is reachable and ready to process requests.
    Returns HTTP 200 if connected, or HTTP 503 if unreachable.
    """
    try:
        is_ready, detail = await mongo_manager.ping()
    except Exception as exc:
        logger.warning("Readiness probe failed unexpectedly: %s", type(exc).__name__)
        is_ready, detail = False, "Database readiness check failed."

    if is_ready:
        return {
            "status": "ready",
            "database": "connected",
            "database_name": settings.MONGODB_DATABASE,
        }

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "unhealthy",
            "database": "disconnected",
            "database_name": settings.MONGODB_DATABASE,
            "error": _safe_health_error(detail),
        },
    )
