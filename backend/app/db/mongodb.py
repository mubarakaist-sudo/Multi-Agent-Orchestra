import asyncio
import logging
import os
import re
from typing import Optional
from pymongo import AsyncMongoClient
from pymongo.errors import ConnectionFailure, OperationFailure, PyMongoError, ServerSelectionTimeoutError

from app.core.config import settings

logger = logging.getLogger(__name__)

_URI_REDACT_RE = re.compile(r"mongodb(?:\+srv)?://[^\s\"']+", re.IGNORECASE)
_KV_SECRET_RE = re.compile(
    r"(['\"]?)(password|passwd|pwd|secret|token|api[_-]?key)\1\s*([:=])\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;\"'&}]+)",
    re.IGNORECASE,
)


def sanitize_db_error(exc: Exception) -> str:
    """Return a short diagnostic string with any MongoDB URIs or credentials redacted."""
    raw = str(exc)
    redacted = _URI_REDACT_RE.sub("mongodb://[REDACTED]", raw)
    redacted = _KV_SECRET_RE.sub(r"\1\2\1\3[REDACTED]", redacted)
    if len(redacted) > 200:
        redacted = redacted[:200] + "..."
    return f"{type(exc).__name__}: {redacted}" if redacted else type(exc).__name__


class MongoDBManager:
    """Manages the MongoDB connection lifecycle using PyMongo AsyncMongoClient."""

    def __init__(self):
        self.client: Optional[AsyncMongoClient] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self) -> None:
        """Initialize or rebind the AsyncMongoClient instance for the active event loop."""
        is_vercel = os.getenv("VERCEL") == "1"
        mongo_uri = (os.getenv("MONGODB_URI") or settings.MONGODB_URI or "").strip()
        if is_vercel:
            if not mongo_uri or "localhost" in mongo_uri or "127.0.0.1" in mongo_uri:
                logger.error("MONGODB_URI is missing or points to localhost in Vercel environment.")
                self.client = None
                self._loop = None
                return

        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None

        # Reuse existing client if it is already bound to the active, open event loop
        if (
            self.client is not None
            and isinstance(self.client, AsyncMongoClient)
            and self._loop is not None
            and not self._loop.is_closed()
            and self._loop is running_loop
        ):
            return

        # Close/drop previous client if switching event loops across serverless invocations
        if self.client is not None and isinstance(self.client, AsyncMongoClient):
            try:
                if self._loop is None or not self._loop.is_closed():
                    await self.client.close()
            except Exception as exc:
                logger.warning("Notice while resetting stale MongoDB client: %s", type(exc).__name__)
            finally:
                self.client = None
                self._loop = None

        try:
            logger.info("Initializing MongoDB AsyncMongoClient (serverless=%s)...", is_vercel)
            # Pool parameters informed by deployment environment (per mongodb-connection):
            # - Serverless (VERCEL=1): maxPoolSize=5 keeps per-instance connections bounded,
            #   minPoolSize=0 avoids holding idle sockets across frozen invocations,
            #   maxIdleTimeMS=30000 prunes unused sockets quickly.
            # - Persistent server: maxPoolSize=20 supports concurrent requests with minPoolSize=0.
            # - Timeouts: MONGODB_TIMEOUT_MS (default 10000ms) covers cross-region Atlas TLS/SRV cold starts.
            pool_kwargs = (
                {
                    "maxPoolSize": 5,
                    "minPoolSize": 0,
                    "maxIdleTimeMS": 30000,
                }
                if is_vercel
                else {
                    "maxPoolSize": 20,
                    "minPoolSize": 0,
                }
            )
            self.client = AsyncMongoClient(
                mongo_uri,
                serverSelectionTimeoutMS=settings.MONGODB_TIMEOUT_MS,
                connectTimeoutMS=settings.MONGODB_TIMEOUT_MS,
                socketTimeoutMS=settings.MONGODB_TIMEOUT_MS,
                **pool_kwargs,
            )
            self._loop = running_loop
            logger.info("MongoDB client created successfully.")
        except Exception as exc:
            logger.error("Failed to initialize MongoDB client: %s", sanitize_db_error(exc))
            self.client = None
            self._loop = None

    async def ensure_connected(self) -> None:
        """Ensure AsyncMongoClient is initialized and bound to the current running loop."""
        if self.client is None:
            await self.connect()
            return

        if isinstance(self.client, AsyncMongoClient) and self._loop is not None:
            try:
                running_loop = asyncio.get_running_loop()
            except RuntimeError:
                running_loop = None
            if self._loop.is_closed() or (running_loop is not None and self._loop is not running_loop):
                await self.connect()

    async def close(self) -> None:
        """Gracefully close the MongoDB client connection."""
        if self.client:
            logger.info("Closing MongoDB connection...")
            if isinstance(self.client, AsyncMongoClient):
                await self.client.close()
            self.client = None
            self._loop = None
            logger.info("MongoDB connection closed.")

    def get_database(self):
        """Get the configured database instance."""
        if not self.client:
            raise RuntimeError("MongoDB client is not initialized. Call connect() first.")
        return self.client[settings.MONGODB_DATABASE]

    async def ping(self) -> tuple[bool, str]:
        """
        Execute a ping command against MongoDB to check readiness.
        Returns a tuple of (is_ready, sanitized_message_or_error).
        """
        await self.ensure_connected()
        if not self.client:
            return False, "MongoDB client is not initialized."

        try:
            db = self.get_database()
            await db.command("ping")
            return True, "connected"
        except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
            logger.warning("MongoDB readiness ping connection failure: %s", sanitize_db_error(exc))
            return False, "Database connection timed out or server is unreachable."
        except OperationFailure as exc:
            code = getattr(exc, "code", None)
            logger.warning("MongoDB readiness ping operation failure (code=%s): %s", code, sanitize_db_error(exc))
            return False, "Database authentication or command failed."
        except PyMongoError as exc:
            logger.warning("MongoDB readiness ping error: %s", sanitize_db_error(exc))
            return False, "Database service is temporarily unavailable."
        except Exception as exc:
            logger.warning("Unexpected readiness ping error: %s", sanitize_db_error(exc))
            return False, "Database readiness check failed."


# Singleton instance shared across the application
mongo_manager = MongoDBManager()
