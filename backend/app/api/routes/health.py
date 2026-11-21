from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.mongodb import mongo_manager

router = APIRouter(tags=["Health"])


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
    is_ready, detail = await mongo_manager.ping()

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
            "error": detail,
        },
    )
