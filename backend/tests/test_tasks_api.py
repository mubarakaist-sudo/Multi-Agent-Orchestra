"""API endpoint integration tests for /api/v1/tasks (T-1 through T-11).

Tests task creation, input validation, background execution, error paths, status retrieval,
and startup reconciliation. Runs completely offline without external network or MongoDB server.
"""
import asyncio
from datetime import datetime, timezone
import json
import os
import sys
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from bson import ObjectId
import httpx
import uvicorn

# Ensure backend root is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app
from app.db.mongodb import mongo_manager
from app.providers.base import ModelResponse, ProviderError


class InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]):
        self._docs = docs
        self._idx = 0

    def sort(self, field: str, direction: int = 1):
        self._docs.sort(key=lambda d: d.get(field) or "", reverse=(direction == -1))
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        self._idx = 0
        return self

    async def __anext__(self):
        if self._idx >= len(self._docs):
            raise StopAsyncIteration
        doc = self._docs[self._idx]
        self._idx += 1
        return doc


class InMemoryCollection:
    """Mock MongoDB async collection backed by an in-memory dictionary."""

    def __init__(self):
        self.docs: dict[ObjectId, dict[str, Any]] = {}

    def find(self, query: dict[str, Any] = None):
        query = query or {}
        matching = []
        for doc in self.docs.values():
            if all(doc.get(k) == v for k, v in query.items()):
                matching.append(dict(doc))
        return InMemoryCursor(matching)

    async def insert_one(self, doc: dict[str, Any]):
        doc_copy = dict(doc)
        if "_id" not in doc_copy:
            doc_copy["_id"] = ObjectId()
        oid = doc_copy["_id"]
        self.docs[oid] = doc_copy
        return MagicMock(inserted_id=oid)

    async def find_one(self, query: dict[str, Any], sort=None):
        if "_id" in query:
            target_id = query["_id"]
            if isinstance(target_id, str):
                target_id = ObjectId(target_id)
            doc = self.docs.get(target_id)
            return dict(doc) if doc else None

        # Filter by other fields (e.g. task_id)
        matching = []
        for doc in self.docs.values():
            match = True
            for k, v in query.items():
                if doc.get(k) != v:
                    match = False
                    break
            if match:
                matching.append(dict(doc))

        if not matching:
            return None

        if sort and sort[0][0] == "sequence":
            matching.sort(key=lambda d: d.get("sequence", 0), reverse=(sort[0][1] == -1))

        return matching[0]

    async def update_one(self, query: dict[str, Any], update: dict[str, Any]):
        target_id = query.get("_id")
        if isinstance(target_id, str):
            target_id = ObjectId(target_id)

        if target_id in self.docs and "$set" in update:
            self.docs[target_id].update(update["$set"])
            return MagicMock(modified_count=1)
        return MagicMock(modified_count=0)

    async def update_many(self, query: dict[str, Any], update: dict[str, Any]):
        count = 0
        for doc in self.docs.values():
            match = True
            for k, v in query.items():
                if doc.get(k) != v:
                    match = False
                    break
            if match:
                if "$set" in update:
                    doc.update(update["$set"])
                count += 1
        return MagicMock(modified_count=count)


class InMemoryDB:
    """Mock MongoDB database providing in-memory collections."""

    def __init__(self):
        self.collections = {
            "conversations": InMemoryCollection(),
            "tasks": InMemoryCollection(),
            "messages": InMemoryCollection(),
            "execution_events": InMemoryCollection(),
        }

    def __getitem__(self, name: str):
        if name not in self.collections:
            self.collections[name] = InMemoryCollection()
        return self.collections[name]


async def run_all_tasks_api_tests():
    print("=== Testing /api/v1/tasks Endpoints (T-1 through T-11) ===")
    mock_db = InMemoryDB()

    # Planner model mock response
    planner_json = json.dumps({
        "intent": "Explain quantum physics",
        "steps": ["Define quantum concept", "Explain atomic scale"],
        "system_prompt": "You are an expert tutor",
        "refined_goal": "Explain quantum physics concisely",
    })
    planner_mock_res = ModelResponse(
        content=planner_json,
        provider="gemini",
        model="gemini-3.5-flash-lite",
        latency_ms=80,
    )
    executor_mock_res = ModelResponse(
        content="Quantum physics describes the behavior of matter and energy at atomic scales.",
        provider="gemini",
        model="gemini-3.5-flash-lite",
        latency_ms=150,
    )

    with patch.object(mongo_manager, "get_database", return_value=mock_db), \
         patch("app.providers.gemini.GeminiProvider.generate", new_callable=AsyncMock) as mock_gen:

        mock_gen.side_effect = [planner_mock_res, executor_mock_res]

        config = uvicorn.Config(app=app, host="127.0.0.1", port=8003, log_level="warning")
        server = uvicorn.Server(config)
        server_task = asyncio.create_task(server.serve())

        while not server.started:
            await asyncio.sleep(0.1)

        _auth_patch = patch(
            "app.api.deps.verify_firebase_token",
            return_value={"uid": "test-user-1", "email": "test@example.com", "email_verified": True},
        )
        _auth_patch.start()
        try:
            async with httpx.AsyncClient(
                base_url="http://127.0.0.1:8003",
                timeout=15.0,
                headers={"Authorization": "Bearer test-token"},
            ) as client:

                # -----------------------------------------------------------
                # T-1: POST /api/v1/tasks valid goal -> 202 Accepted, status=queued
                # -----------------------------------------------------------
                res_create = await client.post(
                    "/api/v1/tasks",
                    json={"goal": "Explain quantum physics in simple terms"},
                )
                print("[T-1] POST /api/v1/tasks (valid goal):", res_create.status_code)
                assert res_create.status_code == 202
                data_t1 = res_create.json()
                task_id = data_t1["task_id"]
                conv_id = data_t1["conversation_id"]
                assert data_t1["status"] == "queued"
                assert ObjectId.is_valid(task_id)
                assert ObjectId.is_valid(conv_id)
                assert "created_at" in data_t1
                assert "updated_at" in data_t1

                # -----------------------------------------------------------
                # T-2: POST /api/v1/tasks empty goal -> 422
                # -----------------------------------------------------------
                res_empty = await client.post("/api/v1/tasks", json={"goal": "   "})
                print("[T-2] POST /api/v1/tasks (empty goal):", res_empty.status_code)
                assert res_empty.status_code == 422

                # -----------------------------------------------------------
                # T-3: POST /api/v1/tasks goal > 10,000 chars -> 422
                # -----------------------------------------------------------
                res_huge = await client.post("/api/v1/tasks", json={"goal": "A" * 10001})
                print("[T-3] POST /api/v1/tasks (goal > 10k chars):", res_huge.status_code)
                assert res_huge.status_code == 422

                # -----------------------------------------------------------
                # T-4: POST /api/v1/tasks invalid conversation_id format -> 422
                # -----------------------------------------------------------
                res_bad_conv = await client.post(
                    "/api/v1/tasks",
                    json={"goal": "Valid goal", "conversation_id": "not-a-24-hex-id"},
                )
                print("[T-4] POST /api/v1/tasks (malformed conversation_id):", res_bad_conv.status_code)
                assert res_bad_conv.status_code == 422

                # -----------------------------------------------------------
                # T-5: POST /api/v1/tasks nonexistent conversation_id (valid hex) -> 404
                # -----------------------------------------------------------
                nonexistent_hex = str(ObjectId())
                res_missing_conv = await client.post(
                    "/api/v1/tasks",
                    json={"goal": "Valid goal", "conversation_id": nonexistent_hex},
                )
                print("[T-5] POST /api/v1/tasks (nonexistent conversation_id):", res_missing_conv.status_code)
                assert res_missing_conv.status_code == 404

                # -----------------------------------------------------------
                # T-6 & T-8: Wait for background task to complete and poll GET
                # -----------------------------------------------------------
                print("[T-8] Awaiting background task completion for task_id:", task_id)
                completed = False
                for _ in range(25):
                    await asyncio.sleep(0.2)
                    res_get = await client.get(f"/api/v1/tasks/{task_id}")
                    assert res_get.status_code == 200
                    task_data = res_get.json()
                    if task_data["status"] == "completed":
                        completed = True
                        break

                assert completed is True, f"Task did not reach completed state in time: {task_data}"
                print("[T-8] Background task successfully executed to 'completed':", task_data["status"])

                # Verify T-6: all TaskResponse fields are present and accurate
                assert task_data["task_id"] == task_id
                assert task_data["conversation_id"] == conv_id
                assert task_data["result"] is not None
                assert "quantum" in task_data["result"].lower()
                assert task_data["started_at"] is not None
                assert task_data["completed_at"] is not None
                print("[T-6] GET /api/v1/tasks/{id} all fields validated.")

                # -----------------------------------------------------------
                # T-7: GET /api/v1/tasks/{id} missing id -> 404
                # -----------------------------------------------------------
                res_not_found = await client.get(f"/api/v1/tasks/{ObjectId()}")
                print("[T-7] GET /api/v1/tasks/{id} (missing id):", res_not_found.status_code)
                assert res_not_found.status_code == 404

                # -----------------------------------------------------------
                # T-9: Background task failure handling (ProviderError)
                # -----------------------------------------------------------
                mock_gen.side_effect = ProviderError(
                    status_code=502,
                    safe_message="Model provider authentication failed. Check your GEMINI_API_KEY.",
                )
                res_fail_task = await client.post(
                    "/api/v1/tasks",
                    json={"goal": "Task that will trigger provider failure"},
                )
                assert res_fail_task.status_code == 202
                failed_task_id = res_fail_task.json()["task_id"]

                failed_detected = False
                for _ in range(25):
                    await asyncio.sleep(0.2)
                    res_fail_get = await client.get(f"/api/v1/tasks/{failed_task_id}")
                    fail_data = res_fail_get.json()
                    if fail_data["status"] == "failed":
                        failed_detected = True
                        break

                assert failed_detected is True
                assert "authentication failed" in fail_data["error_message"].lower()
                print("[T-9] Background task ProviderError cleanly mapped to status='failed'.")

                # -----------------------------------------------------------
                # T-10: Startup reconciliation test
                # -----------------------------------------------------------
                from app.db.repositories.tasks import TaskRepository
                task_repo_direct = TaskRepository(mock_db)
                # Pre-seed 2 tasks in running status
                t_run1 = await task_repo_direct.create("Task 1 running", str(ObjectId()))
                t_run2 = await task_repo_direct.create("Task 2 running", str(ObjectId()))
                await task_repo_direct.update_status(t_run1["_id"], "running")
                await task_repo_direct.update_status(t_run2["_id"], "running")

                # Trigger reconciliation
                count_fixed = await task_repo_direct.mark_orphaned_running_tasks_failed()
                assert count_fixed >= 2

                doc1 = await task_repo_direct.get_by_id(t_run1["_id"])
                assert doc1["status"] == "failed"
                assert doc1["error_message"] == "server_restart_interrupted"
                print("[T-10] Startup reconciliation correctly marked orphaned running tasks as failed.")

                # -----------------------------------------------------------
                # T-11: Existing endpoints (/health, /api/v1/provider/health) intact
                # -----------------------------------------------------------
                res_health = await client.get("/health")
                assert res_health.status_code == 200
                assert res_health.json()["status"] == "ok"

                res_prov_health = await client.get("/api/v1/provider/health")
                assert res_prov_health.status_code == 200
                assert res_prov_health.json()["provider"] == "gemini"
                print("[T-11] Existing health probes intact.")

        finally:
            server.should_exit = True
            await server_task

    print("=== ALL 11 TASKS API INTEGRATION TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_all_tasks_api_tests())
