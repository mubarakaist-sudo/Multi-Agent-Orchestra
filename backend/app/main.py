from contextlib import asynccontextmanager
import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db.mongodb import mongo_manager
from app.db.repositories.tasks import TaskRepository
from app.db.repositories.messages import MessageRepository
from app.db.repositories.events import ExecutionEventRepository
from app.db.repositories.users import UserRepository
from app.db.repositories.tokens import TokenRepository
from app.db.repositories.sessions import SessionRepository
from app.orchestration.graph import build_workflow
from app.providers.factory import provider_factory
from app.api.routes.health import router as health_router
from app.api.routes.prompt import router as prompt_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.conversations import router as conversations_router
from app.api.routes.auth import router as auth_router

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
    reconciliation for interrupted tasks, and compiles the orchestration graph.
    """
    logger.info("Starting up Multi-Agent Orchestra Backend...")
    await mongo_manager.connect()
    await provider_factory.startup()

    # Startup reconciliation & workflow compilation
    try:
        db = mongo_manager.get_database()
        task_repo = TaskRepository(db)
        msg_repo = MessageRepository(db)
        event_repo = ExecutionEventRepository(db)
        provider = provider_factory.get_provider()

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

        # Compile and store workflow graph on app.state
        app.state.workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
        logger.info("LangGraph orchestration workflow compiled and ready.")
    except Exception as exc:
        logger.warning("Startup reconciliation / workflow compilation skipped or deferred: %s", exc)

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

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"^https?://.*\.trycloudflare\.com$",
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
