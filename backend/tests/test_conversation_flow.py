"""Integration tests for persistent multi-turn conversations.

What we test:
1. First message (no conversation_id) → creates 1 conversation, returns conversation_id.
2. Second and third messages with that conversation_id → reuse the same conversation.
3. All 3 tasks have the same conversation_id.
4. Exactly 3 user messages persisted (one per task; assistant msgs depend on background completion).
5. Malformed conversation_id → 422.
6. Non-existent conversation_id → 404.

Note: The verifier is deterministic (no LLM). The executor LLM mock must return a response
that passes all 5 checks: non-empty, ≥20 chars, no error prefix, keyword from goal, no sentinel.
The planner LLM mock must return valid PlannerOutput JSON.
"""
import asyncio
import os
import sys
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, patch
from bson import ObjectId
import httpx

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app
from app.db.mongodb import mongo_manager
from app.providers.base import ModelResponse


# ---------------------------------------------------------------------------
# In-memory MongoDB stubs
# ---------------------------------------------------------------------------

class InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]):
        self._docs = list(docs)
        self._idx = 0

    def sort(self, field: str, direction: int = 1):
        self._docs.sort(key=lambda d: d.get(field) or "", reverse=(direction == -1))
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._idx >= len(self._docs):
            raise StopAsyncIteration
        doc = self._docs[self._idx]
        self._idx += 1
        return doc


class InMemoryCollection:
    def __init__(self):
        self.docs: dict[Any, dict[str, Any]] = {}

    async def insert_one(self, doc: dict[str, Any]):
        doc_copy = dict(doc)
        if "_id" not in doc_copy:
            doc_copy["_id"] = ObjectId()
        self.docs[doc_copy["_id"]] = doc_copy
        res = AsyncMock()
        res.inserted_id = doc_copy["_id"]
        return res

    async def find_one(self, query: dict[str, Any], *args, **kwargs):
        for doc in self.docs.values():
            if self._matches(doc, query):
                return dict(doc)
        return None

    def find(self, query: dict[str, Any]):
        matched = [dict(d) for d in self.docs.values() if self._matches(d, query)]
        return InMemoryCursor(matched)

    async def update_one(self, query: dict[str, Any], update: dict[str, Any], *args, **kwargs):
        res = AsyncMock()
        res.modified_count = 0
        for _id, doc in self.docs.items():
            if self._matches(doc, query):
                if "$set" in update:
                    doc.update(update["$set"])
                res.modified_count = 1
                return res
        return res

    async def delete_one(self, query: dict[str, Any]):
        for _id, doc in list(self.docs.items()):
            if self._matches(doc, query):
                del self.docs[_id]
                return

    async def count_documents(self, query: dict[str, Any]):
        return sum(1 for d in self.docs.values() if self._matches(d, query))

    async def create_index(self, *args, **kwargs):
        pass  # no-op for in-memory

    def _matches(self, doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for k, v in query.items():
            if k == "$or":
                if not any(self._matches(doc, sub) for sub in v):
                    return False
            elif isinstance(v, dict):
                # handle operators like {"$in": [...]}
                doc_val = doc.get(k)
                if "$in" in v and doc_val not in v["$in"]:
                    return False
                if "$ne" in v and doc_val == v["$ne"]:
                    return False
            elif doc.get(k) != v:
                return False
        return True


class InMemoryDB:
    def __init__(self):
        self._cols: dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._cols:
            self._cols[name] = InMemoryCollection()
        return self._cols[name]

    def get_collection(self, name: str) -> InMemoryCollection:
        return self[name]


# ---------------------------------------------------------------------------
# Planner JSON that satisfies PlannerOutput schema
# ---------------------------------------------------------------------------
PLANNER_JSON = """{
  "intent": "study timetable planning",
  "steps": ["Analyze the goal", "Create a structured timetable"],
  "system_prompt": "You are a helpful study planning assistant.",
  "refined_goal": "Create a detailed 3-day study timetable with clear time blocks."
}"""

# Executor response that passes ALL 5 verifier checks:
# - non-empty ✓
# - >= 20 chars ✓
# - no error prefix ✓
# - contains keyword from goal ("study" or "timetable") ✓
# - no provider-error sentinel ✓
EXECUTOR_RESPONSE = (
    "Here is your study timetable:\n"
    "Day 1: Math 9-11am, Physics 2-4pm\n"
    "Day 2: Chemistry 9-11am, Biology 2-4pm\n"
    "Day 3: Review all subjects 9am-12pm.\n"
    "This timetable helps you study effectively."
)


async def run_tests():
    db = InMemoryDB()
    # Inject into mongo_manager BEFORE the app lifespan fires
    mongo_manager._db = db

    call_count = [0]

    async def mock_generate(self_provider, messages, options=None, **kwargs) -> ModelResponse:
        call_count[0] += 1
        # Decide which response based on the last message role/content
        last_content = ""
        if messages:
            last_content = messages[-1].content if hasattr(messages[-1], "content") else str(messages[-1])

        # Planner calls have a system message instructing JSON output
        # Executor calls have the refined_goal as the last user message
        if "json" in last_content.lower() or "intent" in last_content.lower() or "plan" in last_content.lower():
            content = PLANNER_JSON
        else:
            content = EXECUTOR_RESPONSE

        return ModelResponse(
            content=content,
            provider="gemini",
            model="gemini-test",
            latency_ms=1.0,
            usage={"prompt_tokens": 5, "completion_tokens": 20},
        )

    with patch("app.providers.gemini.GeminiProvider.generate", mock_generate), \
         patch.object(mongo_manager, "get_database", return_value=db), \
         patch.object(mongo_manager, "client", new=True), \
         patch("app.api.deps.verify_firebase_token", return_value={"uid": "test-user-1", "email": "test@example.com", "email_verified": True}):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"Authorization": "Bearer test-token"},
        ) as client:

            # ------------------------------------------------------------------
            # Test 1: First message — no conversation_id
            # ------------------------------------------------------------------
            r1 = await client.post(
                "/api/v1/tasks",
                json={"goal": "Create a 3-day study timetable."},
            )
            assert r1.status_code == 202, f"[T1] Expected 202, got {r1.status_code}: {r1.text}"
            t1 = r1.json()
            conv_id = t1.get("conversation_id")
            assert conv_id, f"[T1] Expected conversation_id in response, got: {t1}"
            task1_conv = t1["conversation_id"]
            print(f"[T1] PASS — task_id={t1['task_id']}, conversation_id={conv_id}")

            # Give background task time to complete
            await asyncio.sleep(0.5)

            # ------------------------------------------------------------------
            # Test 2: Second message — same conversation_id
            # ------------------------------------------------------------------
            r2 = await client.post(
                "/api/v1/tasks",
                json={
                    "goal": "Make the second day lighter in that study timetable.",
                    "conversation_id": conv_id,
                },
            )
            assert r2.status_code == 202, f"[T2] Expected 202, got {r2.status_code}: {r2.text}"
            t2 = r2.json()
            assert t2.get("conversation_id") == conv_id, (
                f"[T2] Expected same conversation_id={conv_id}, got={t2.get('conversation_id')}"
            )
            print(f"[T2] PASS — task_id={t2['task_id']}, conversation_id={t2['conversation_id']}")
            await asyncio.sleep(0.5)

            # ------------------------------------------------------------------
            # Test 3: Third message — same conversation_id
            # ------------------------------------------------------------------
            r3 = await client.post(
                "/api/v1/tasks",
                json={
                    "goal": "Add a 30-minute study break each day in the timetable.",
                    "conversation_id": conv_id,
                },
            )
            assert r3.status_code == 202, f"[T3] Expected 202, got {r3.status_code}: {r3.text}"
            t3 = r3.json()
            assert t3.get("conversation_id") == conv_id, (
                f"[T3] Expected same conversation_id={conv_id}, got={t3.get('conversation_id')}"
            )
            print(f"[T3] PASS — task_id={t3['task_id']}, conversation_id={t3['conversation_id']}")
            await asyncio.sleep(0.5)

            # ------------------------------------------------------------------
            # Test 4: Exactly 1 conversation document
            # ------------------------------------------------------------------
            n_convs = len(db["conversations"].docs)
            assert n_convs == 1, f"[T4] Expected 1 conversation, got {n_convs}"
            print(f"[T4] PASS — exactly 1 conversation document")

            # ------------------------------------------------------------------
            # Test 5: 3 user messages (one per task), all in same conversation
            # ------------------------------------------------------------------
            user_msgs = [
                m for m in db["messages"].docs.values()
                if m.get("role") == "user"
            ]
            assert len(user_msgs) == 3, f"[T5] Expected 3 user messages, got {len(user_msgs)}"
            for m in user_msgs:
                assert str(m.get("conversation_id")) == conv_id, (
                    f"[T5] User message has wrong conversation_id: {m.get('conversation_id')}"
                )
            print(f"[T5] PASS — 3 user messages all under conversation_id={conv_id}")

            # ------------------------------------------------------------------
            # Test 6: All 3 tasks reference the same conversation_id
            # ------------------------------------------------------------------
            tasks_col = db["tasks"].docs
            assert len(tasks_col) == 3, f"[T6] Expected 3 tasks, got {len(tasks_col)}"
            for task_doc in tasks_col.values():
                assert str(task_doc.get("conversation_id")) == conv_id, (
                    f"[T6] Task has wrong conversation_id: {task_doc.get('conversation_id')}"
                )
            print(f"[T6] PASS — all 3 tasks reference conversation_id={conv_id}")

            # ------------------------------------------------------------------
            # Test 7: Malformed conversation_id → 422
            # ------------------------------------------------------------------
            r_mal = await client.post(
                "/api/v1/tasks",
                json={"goal": "Test malformed id.", "conversation_id": "not-a-valid-objectid"},
            )
            assert r_mal.status_code == 422, (
                f"[T7] Expected 422 for malformed conversation_id, got {r_mal.status_code}"
            )
            print(f"[T7] PASS — malformed conversation_id returns 422")

            # ------------------------------------------------------------------
            # Test 8: Non-existent conversation_id → 404
            # ------------------------------------------------------------------
            r_miss = await client.post(
                "/api/v1/tasks",
                json={"goal": "Test missing conversation.", "conversation_id": str(ObjectId())},
            )
            assert r_miss.status_code == 404, (
                f"[T8] Expected 404 for nonexistent conversation_id, got {r_miss.status_code}: {r_miss.text}"
            )
            print(f"[T8] PASS — nonexistent conversation_id returns 404")

    print("\n✅ ALL MULTI-TURN CONVERSATION TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_tests())
