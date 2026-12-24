from contextlib import asynccontextmanager
import logging
import os
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.db.mongodb import mongo_manager, sanitize_db_error
from app.db.repositories.tasks import TaskRepository
from app.db.repositories.users import UserRepository
from app.db.repositories.tokens import TokenRepository
from app.db.repositories.sessions import SessionRepository
from app.providers.factory import provider_factory
from app.api.routes.health import router as health_router
from app.api.routes.prompt import router as prompt_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.conversations import router as conversations_router
from app.api.routes.auth import router as auth_router
from app.api.routes.uploads import router as uploads_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("multi-agent-orchestra")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Initializes database connections, model provider transports, executes startup
    reconciliation for interrupted tasks, and ensures database indexes.
    """
    logger.info("Starting up Multi-Agent Orchestra Backend...")
    await mongo_manager.connect()
    await provider_factory.startup()

    # Startup reconciliation & index initialization
    try:
        db = mongo_manager.get_database()
        task_repo = TaskRepository(db)

        # Reconcile orphaned running tasks from prior unexpected crash/restart (local/persistent only)
        if os.getenv("VERCEL") != "1":
            orphaned_count = await task_repo.mark_orphaned_running_tasks_failed()
            if orphaned_count > 0:
                logger.warning(
                    "Startup reconciliation: marked %d orphaned 'running' task(s) as failed with 'server_restart_interrupted'.",
                    orphaned_count,
                )

        # Ensure authentication & session indexes
        user_repo = UserRepository(db)
        token_repo = TokenRepository(db)
        session_repo = SessionRepository(db)
        await user_repo.ensure_indexes()
        await token_repo.ensure_indexes()
        await session_repo.ensure_indexes()
    except Exception as exc:
        logger.warning(
            "Startup reconciliation / index initialization skipped or deferred: %s",
            sanitize_db_error(exc),
        )

    yield

    logger.info("Shutting down Multi-Agent Orchestra Backend...")
    await provider_factory.close()
    await mongo_manager.close()


app = FastAPI(
    title="Multi-Agent Orchestra API",
    description="Backend API service for Multi-Agent Orchestra coordination platform",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(PyMongoError)
async def pymongo_exception_handler(request: Request, exc: PyMongoError):
    """Map unhandled PyMongo driver/Atlas errors to safe 503 responses without leaking secrets."""
    code = getattr(exc, "code", None)
    logger.error(
        "Database error on %s %s (%s, code=%s): %s",
        request.method,
        request.url.path,
        type(exc).__name__,
        code,
        sanitize_db_error(exc),
    )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Database service is temporarily unavailable."},
    )


# CORS configuration
_allowed_origins = list(
    dict.fromkeys(
        [
            *settings.cors_origins_list,
            "https://multi-agent-orchestra-s9u2.vercel.app",
        ]
    )
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=r"^https?://.*\.trycloudflare\.com$|^https://.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routes
app.include_router(health_router)
app.include_router(prompt_router)
app.include_router(tasks_router)
app.include_router(conversations_router)
app.include_router(auth_router)
app.include_router(uploads_router)


@app.get("/")
async def root():
    """Root endpoint providing service information."""
    return {
        "name": "Multi-Agent Orchestra API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "ready": "/health/ready",
        "provider_health": "/api/v1/provider/health",
    }
