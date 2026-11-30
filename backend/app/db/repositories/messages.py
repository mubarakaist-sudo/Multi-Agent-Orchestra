"""Repository for managing chat message documents in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MessageRepository:
    """Data access repository for the 'messages' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["messages"]

    async def create(
        self,
        conversation_id: str,
        role: str,
        content: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> dict[str, Any]:
        """Insert a message document into the conversation timeline."""
        now = _utc_now()
        doc = {
            "conversation_id": ObjectId(conversation_id),
            "role": role,
            "content": content,
            "provider": provider,
            "model": model,
            "created_at": now,
        }
        res = await self._collection.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        doc["conversation_id"] = str(doc["conversation_id"])
        return doc

    async def get_by_id(self, message_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a message by id."""
        try:
            obj_id = ObjectId(message_id)
        except (InvalidId, TypeError):
            return None

        doc = await self._collection.find_one({"_id": obj_id})
        if doc:
            doc["_id"] = str(doc["_id"])
            if isinstance(doc.get("conversation_id"), ObjectId):
                doc["conversation_id"] = str(doc["conversation_id"])
        return doc

    async def get_by_conversation(self, conversation_id: str) -> list[dict[str, Any]]:
        """Retrieve all messages for a given conversation sorted chronologically."""
        try:
            obj_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            return []

        cursor = self._collection.find({"conversation_id": obj_id}).sort("created_at", 1)
        messages = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            doc["conversation_id"] = str(doc["conversation_id"])
            messages.append(doc)
        return messages

    async def delete_by_conversation(self, conversation_id: str) -> int:
        """Delete all messages belonging to a conversation."""
        try:
            obj_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            return 0
        res = await self._collection.delete_many({"conversation_id": obj_id})
        return res.deleted_count
