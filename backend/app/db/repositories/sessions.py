"""Repository for managing server-side user sessions in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SessionRepository:
    """Data access repository for the 'sessions' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["sessions"]

    async def ensure_indexes(self) -> None:
        """Enforces session lookup uniqueness and TTL expiration."""
        try:
            await self._collection.create_index(
                "session_id_hash",
                unique=True,
                name="idx_sessions_hash_unique",
            )
            await self._collection.create_index(
                "user_id",
                name="idx_sessions_user_id",
            )
            await self._collection.create_index(
                "expires_at",
                expireAfterSeconds=0,
                name="idx_sessions_ttl",
            )
        except Exception as exc:
            logger.warning("Failed to create index on sessions: %s", exc)

    async def create_session(
        self,
        session_id_hash: str,
        user_id: str,
        expires_at: datetime,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> dict[str, Any]:
        """Creates a server-side session record storing only the SHA-256 session identifier hash."""
        now = _utc_now()
        doc = {
            "session_id_hash": session_id_hash,
            "user_id": ObjectId(user_id),
            "created_at": now,
            "last_accessed_at": now,
            "expires_at": expires_at,
            "user_agent": user_agent,
            "ip_address": ip_address,
        }
        res = await self._collection.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        doc["user_id"] = str(doc["user_id"])
        return doc

    async def get_session(self, session_id_hash: str) -> Optional[dict[str, Any]]:
        """Retrieves an active session if it exists and has not expired."""
        now = _utc_now()
        doc = await self._collection.find_one({
            "session_id_hash": session_id_hash,
            "expires_at": {"$gt": now},
        })
        if doc:
            doc["_id"] = str(doc["_id"])
            doc["user_id"] = str(doc["user_id"])
        return doc

    async def touch_session(self, session_id_hash: str) -> bool:
        """Updates last_accessed_at timestamp for active session."""
        now = _utc_now()
        res = await self._collection.update_one(
            {"session_id_hash": session_id_hash},
            {"$set": {"last_accessed_at": now}},
        )
        return res.modified_count > 0

    async def delete_session(self, session_id_hash: str) -> bool:
        """Deletes a session on explicit logout."""
        res = await self._collection.delete_one({"session_id_hash": session_id_hash})
        return res.deleted_count > 0

    async def delete_all_user_sessions(self, user_id: str) -> int:
        """Terminates all active sessions for a user (e.g. after password reset)."""
        try:
            obj_user_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return 0

        res = await self._collection.delete_many({"user_id": obj_user_id})
        return res.deleted_count
