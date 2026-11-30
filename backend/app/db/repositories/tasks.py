"""Repository for managing task documents and lifecycle transitions in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TaskRepository:
    """Data access repository for the 'tasks' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["tasks"]

    async def create(
        self,
        goal: str,
        conversation_id: str,
        provider: str = "gemini",
        model: str = "gemini-3.5-flash-lite",
        workflow_name: str = "standard_orchestration",
        user_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Insert a newly queued task."""
        now = _utc_now()
        doc = {
            "conversation_id": ObjectId(conversation_id),
            "user_id": user_id,
            "goal": goal.strip(),
            "status": "queued",
            "workflow_name": workflow_name,
            "provider": provider,
            "model": model,
            "file_ids": [],
            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "completed_at": None,
            "result_message_id": None,
            "error_message": None,
        }
        res = await self._collection.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        doc["conversation_id"] = str(doc["conversation_id"])
        return doc

    async def get_by_id(self, task_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a task document by its hex string id."""
        try:
            obj_id = ObjectId(task_id)
        except (InvalidId, TypeError):
            return None

        doc = await self._collection.find_one({"_id": obj_id})
        if doc:
            doc["_id"] = str(doc["_id"])
            if isinstance(doc.get("conversation_id"), ObjectId):
                doc["conversation_id"] = str(doc["conversation_id"])
            if isinstance(doc.get("result_message_id"), ObjectId):
                doc["result_message_id"] = str(doc["result_message_id"])
        return doc

    async def update_status(
        self,
        task_id: str,
        status: str,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
        result_message_id: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> bool:
        """
        Atomically update the task status and associated lifecycle timestamps.
        Applies atomic $set operator with updated_at timestamp.
        """
        try:
            obj_id = ObjectId(task_id)
        except (InvalidId, TypeError):
            return False

        now = _utc_now()
        set_fields: dict[str, Any] = {
            "status": status,
            "updated_at": now,
        }

        if status == "running":
            set_fields["started_at"] = started_at or now
        elif status == "completed":
            set_fields["completed_at"] = completed_at or now
            if result_message_id:
                try:
                    set_fields["result_message_id"] = ObjectId(result_message_id)
                except (InvalidId, TypeError):
                    set_fields["result_message_id"] = result_message_id
        elif status == "failed":
            set_fields["error_message"] = error_message or "Task execution failed."

        res = await self._collection.update_one({"_id": obj_id}, {"$set": set_fields})
        return res.modified_count > 0

    async def mark_orphaned_running_tasks_failed(self) -> int:
        """
        Startup reconciliation routine.
        Called once at application startup before serving requests.
        Marks any task with status='running' as 'failed' with error reason 'server_restart_interrupted'.
        Safe under single-process MVP assumption.
        """
        now = _utc_now()
        res = await self._collection.update_many(
            {"status": "running"},
            {
                "$set": {
                    "status": "failed",
                    "error_message": "server_restart_interrupted",
                    "updated_at": now,
                }
            },
        )
        return res.modified_count

    async def list_recent(self, limit: int = 50, user_id: Optional[str] = None) -> list[dict[str, Any]]:
        """Retrieve recent task documents ordered by created_at descending."""
        query: dict[str, Any] = {}
        if user_id:
            query["user_id"] = user_id
        cursor = self._collection.find(query).sort("created_at", -1).limit(limit)
        tasks = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            if isinstance(doc.get("conversation_id"), ObjectId):
                doc["conversation_id"] = str(doc["conversation_id"])
            if isinstance(doc.get("result_message_id"), ObjectId):
                doc["result_message_id"] = str(doc["result_message_id"])
            tasks.append(doc)
        return tasks
