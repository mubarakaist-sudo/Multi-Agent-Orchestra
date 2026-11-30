"""Repository for managing execution events in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ExecutionEventRepository:
    """Data access repository for the append-only 'execution_events' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["execution_events"]

    async def append(
        self,
        task_id: str,
        component: str,
        event_type: str,
        status: str,
        summary: str,
        duration_ms: Optional[int] = None,
    ) -> dict[str, Any]:
        """
        Append a new execution event to the task's timeline.
        Automatically calculates the monotonic sequence number.
        """
        try:
            obj_task_id = ObjectId(task_id)
        except (InvalidId, TypeError) as exc:
            raise ValueError(f"Invalid task_id '{task_id}': must be a 24-character hexadecimal ObjectId.") from exc

        # Determine next sequence number
        last_event = await self._collection.find_one(
            {"task_id": obj_task_id},
            sort=[("sequence", -1)],
        )
        next_seq = (last_event["sequence"] + 1) if last_event and "sequence" in last_event else 1

        now = _utc_now()
        doc = {
            "task_id": obj_task_id,
            "sequence": next_seq,
            "component": component,
            "event_type": event_type,
            "status": status,
            "summary": summary,
            "created_at": now,
            "duration_ms": duration_ms,
        }

        res = await self._collection.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        doc["task_id"] = str(doc["task_id"])
        return doc

    async def get_by_task_id(self, task_id: str) -> list[dict[str, Any]]:
        """Retrieve all execution events for a task sorted in ascending sequence order."""
        try:
            obj_task_id = ObjectId(task_id)
        except (InvalidId, TypeError):
            return []

        cursor = self._collection.find({"task_id": obj_task_id}).sort("sequence", 1)
        events = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            doc["task_id"] = str(doc["task_id"])
            events.append(doc)
        return events
