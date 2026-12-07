import logging
import os
from typing import Optional
from pymongo import AsyncMongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from app.core.config import settings

logger = logging.getLogger(__name__)


class MongoDBManager:
    """Manages the MongoDB connection lifecycle using PyMongo AsyncMongoClient."""

    def __init__(self):
        self.client: Optional[AsyncMongoClient] = None

    async def connect(self) -> None:
        """Initialize the AsyncMongoClient instance."""
        if os.getenv("VERCEL") == "1":
            env_uri = os.getenv("MONGODB_URI", "").strip()
            if not env_uri or "localhost" in env_uri or "127.0.0.1" in env_uri:
                logger.error("MONGODB_URI is missing or points to localhost in Vercel environment.")
                self.client = None
                raise RuntimeError("MONGODB_URI is not configured for Vercel production.")

        try:
            logger.info("Initializing MongoDB AsyncMongoClient...")
            self.client = AsyncMongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=settings.MONGODB_TIMEOUT_MS,
                connectTimeoutMS=settings.MONGODB_TIMEOUT_MS,
                socketTimeoutMS=settings.MONGODB_TIMEOUT_MS,
            )
            logger.info("MongoDB client created successfully.")
        except Exception as exc:
            logger.error("Failed to initialize MongoDB client: %s", exc)
            self.client = None

    async def close(self) -> None:
        """Gracefully close the MongoDB client connection."""
        if self.client:
            logger.info("Closing MongoDB connection...")
            await self.client.close()
            self.client = None
            logger.info("MongoDB connection closed.")

    def get_database(self):
        """Get the configured database instance."""
        if not self.client:
            raise RuntimeError("MongoDB client is not initialized. Call connect() first.")
        return self.client[settings.MONGODB_DATABASE]

    async def ping(self) -> tuple[bool, str]:
        """
        Execute a ping command against MongoDB to check readiness.
        Returns a tuple of (is_ready, message_or_error).
        """
        if not self.client:
            return False, "MongoDB client is not initialized"

        try:
            db = self.get_database()
            # Send ping command to check if database is responding
            await db.command("ping")
            return True, "connected"
        except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
            return False, f"Connection timeout: {exc}"
        except Exception as exc:
            return False, f"Database error: {exc}"


# Singleton instance shared across the application
mongo_manager = MongoDBManager()
