"""Repository for managing single-use authentication tokens (email verification & password reset)."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TokenRepository:
    """Data access repository for the 'auth_tokens' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["auth_tokens"]

    async def ensure_indexes(self) -> None:
        """Enforces lookup indexes and TTL expiration on tokens."""
        try:
            await self._collection.create_index(
                [("token_hash", 1), ("purpose", 1)],
                name="idx_tokens_hash_purpose",
            )
            await self._collection.create_index(
                [("user_id", 1), ("purpose", 1)],
                name="idx_tokens_user_purpose",
            )
            await self._collection.create_index(
                "expires_at",
                expireAfterSeconds=0,
                name="idx_tokens_ttl",
            )
        except Exception as exc:
            logger.warning("Failed to create index on auth_tokens: %s", exc)

    async def create_token(
        self,
        user_id: str,
        token_hash: str,
        purpose: str,
        expires_at: datetime,
    ) -> dict[str, Any]:
        """Creates a single-use token record storing only the cryptographic token hash."""
        now = _utc_now()
        doc = {
            "user_id": ObjectId(user_id),
            "token_hash": token_hash,
            "purpose": purpose,
            "expires_at": expires_at,
            "used_at": None,
            "created_at": now,
        }
        res = await self._collection.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        doc["user_id"] = str(doc["user_id"])
        return doc

    async def get_by_hash_and_purpose(self, token_hash: str, purpose: str) -> Optional[dict[str, Any]]:
        """Retrieves a token record by hash and purpose."""
        doc = await self._collection.find_one({"token_hash": token_hash, "purpose": purpose})
        if doc:
            doc["_id"] = str(doc["_id"])
            doc["user_id"] = str(doc["user_id"])
        return doc

    async def mark_used(self, token_id: str) -> bool:
        """Marks a token as consumed, preventing any secondary use."""
        try:
            obj_id = ObjectId(token_id)
        except (InvalidId, TypeError):
            return False

        now = _utc_now()
        res = await self._collection.update_one(
            {"_id": obj_id, "used_at": None},
            {"$set": {"used_at": now}},
        )
        return res.modified_count > 0

    async def invalidate_pending_tokens(self, user_id: str, purpose: str) -> int:
        """Invalidates older pending tokens for a user and purpose (e.g. before sending a new link)."""
        try:
            obj_user_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return 0

        now = _utc_now()
        res = await self._collection.update_many(
            {"user_id": obj_user_id, "purpose": purpose, "used_at": None},
            {"$set": {"used_at": now}},
        )
        return res.modified_count
