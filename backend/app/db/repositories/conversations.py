"""Repository for managing conversation documents in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ConversationRepository:
    """Data access repository for the 'conversations' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["conversations"]

    async def create(self, title: str, user_id: Optional[str] = None) -> dict[str, Any]:
        """Insert a new conversation document."""
        now = _utc_now()
        doc = {
            "title": title.strip(),
            "user_id": user_id,
            "created_at": now,
            "updated_at": now,
            "status": "active",
        }
        res = await self._collection.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        return doc

    async def get_by_id(self, conversation_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a conversation document by its hex string id."""
        try:
            obj_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            return None

        doc = await self._collection.find_one({"_id": obj_id})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def list_recent(self, limit: int = 50, user_id: Optional[str] = None) -> list[dict[str, Any]]:
        """Retrieve recent conversations ordered by updated_at descending."""
        query: dict[str, Any] = {}
        if user_id:
            query["user_id"] = user_id
        cursor = self._collection.find(query).sort("updated_at", -1).limit(limit)
        convs = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            convs.append(doc)
        return convs

    async def touch(self, conversation_id: str) -> bool:
        """Update updated_at timestamp on conversation activity."""
        try:
            obj_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            return False
        res = await self._collection.update_one(
            {"_id": obj_id},
            {"$set": {"updated_at": _utc_now()}},
        )
        return res.modified_count > 0

    async def rename(self, conversation_id: str, title: str, user_id: Optional[str] = None) -> Optional[dict[str, Any]]:
        """Rename a conversation owned by user_id."""
        try:
            obj_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            return None
        query: dict[str, Any] = {"_id": obj_id}
        if user_id:
            query["user_id"] = user_id
        now = _utc_now()
        res = await self._collection.update_one(
            query,
            {"$set": {"title": title.strip(), "updated_at": now}},
        )
        if res.matched_count == 0:
            return None
        return await self.get_by_id(conversation_id)

    async def delete(self, conversation_id: str, user_id: Optional[str] = None) -> bool:
        """Delete a conversation owned by user_id."""
        try:
            obj_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            return False
        query: dict[str, Any] = {"_id": obj_id}
        if user_id:
            query["user_id"] = user_id
        res = await self._collection.delete_one(query)
        return res.deleted_count > 0
