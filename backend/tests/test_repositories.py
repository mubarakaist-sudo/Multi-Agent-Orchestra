"""Automated offline tests for MongoDB repositories (Mocked).

Tests data access operations, sequence increments, atomic updates, and startup reconciliation.
Runs without an active MongoDB server.
"""
import asyncio
from datetime import datetime, timezone
import os
import sys
from unittest.mock import AsyncMock, MagicMock
from bson import ObjectId

# Ensure backend root is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.db.repositories.conversations import ConversationRepository
from app.db.repositories.tasks import TaskRepository
from app.db.repositories.messages import MessageRepository
from app.db.repositories.events import ExecutionEventRepository


async def test_r1_conversation_create():
    """R-1: ConversationRepository.create() inserts correct document and returns id."""
    mock_coll = MagicMock()
    inserted_id = ObjectId()
    mock_coll.insert_one = AsyncMock(return_value=MagicMock(inserted_id=inserted_id))
    db = {"conversations": mock_coll}

    repo = ConversationRepository(db)
    result = await repo.create("Test Conversation Title")

    assert result["_id"] == str(inserted_id)
    assert result["title"] == "Test Conversation Title"
    assert result["status"] == "active"
    assert isinstance(result["created_at"], datetime)
    assert isinstance(result["updated_at"], datetime)
    mock_coll.insert_one.assert_awaited_once()
    print("PASS: R-1 ConversationRepository.create()")


async def test_r2_conversation_get_by_id():
    """R-2: ConversationRepository.get_by_id() returns document or None on invalid/missing."""
    mock_coll = MagicMock()
    valid_id = ObjectId()
    mock_coll.find_one = AsyncMock(side_effect=lambda q: {"_id": valid_id, "title": "Existing"} if q.get("_id") == valid_id else None)
    db = {"conversations": mock_coll}

    repo = ConversationRepository(db)
    found = await repo.get_by_id(str(valid_id))
    assert found is not None
    assert found["_id"] == str(valid_id)
    assert found["title"] == "Existing"

    missing = await repo.get_by_id(str(ObjectId()))
    assert missing is None

    invalid = await repo.get_by_id("invalid-hex-string")
    assert invalid is None
    print("PASS: R-2 ConversationRepository.get_by_id()")


async def test_r3_task_create():
    """R-3: TaskRepository.create() inserts with status='queued', created_at, updated_at."""
    mock_coll = MagicMock()
    task_id = ObjectId()
    conv_id = str(ObjectId())
    mock_coll.insert_one = AsyncMock(return_value=MagicMock(inserted_id=task_id))
    db = {"tasks": mock_coll}

    repo = TaskRepository(db)
    result = await repo.create(
        goal="Explain quantum physics",
        conversation_id=conv_id,
        provider="gemini",
        model="gemini-3.5-flash-lite",
    )

    assert result["_id"] == str(task_id)
    assert result["conversation_id"] == conv_id
    assert result["status"] == "queued"
    assert result["started_at"] is None
    assert result["completed_at"] is None
    assert result["result_message_id"] is None
    assert result["error_message"] is None
    assert isinstance(result["created_at"], datetime)
    assert isinstance(result["updated_at"], datetime)
    print("PASS: R-3 TaskRepository.create()")


async def test_r4_task_update_status_running():
    """R-4: TaskRepository.update_status(task_id, 'running') sets started_at and updated_at."""
    mock_coll = MagicMock()
    mock_coll.update_one = AsyncMock(return_value=MagicMock(modified_count=1))
    db = {"tasks": mock_coll}

    repo = TaskRepository(db)
    t_id = str(ObjectId())
    success = await repo.update_status(t_id, "running")
    assert success is True

    mock_coll.update_one.assert_awaited_once()
    call_args = mock_coll.update_one.call_args[0]
    query, update = call_args[0], call_args[1]
    assert query["_id"] == ObjectId(t_id)
    assert update["$set"]["status"] == "running"
    assert "started_at" in update["$set"]
    assert "updated_at" in update["$set"]
    print("PASS: R-4 TaskRepository.update_status('running')")


async def test_r5_task_update_status_completed():
    """R-5: TaskRepository.update_status(task_id, 'completed') sets completed_at and result_message_id."""
    mock_coll = MagicMock()
    mock_coll.update_one = AsyncMock(return_value=MagicMock(modified_count=1))
    db = {"tasks": mock_coll}

    repo = TaskRepository(db)
    t_id = str(ObjectId())
    msg_id = str(ObjectId())
    success = await repo.update_status(t_id, "completed", result_message_id=msg_id)
    assert success is True

    call_args = mock_coll.update_one.call_args[0]
    update = call_args[1]["$set"]
    assert update["status"] == "completed"
    assert "completed_at" in update
    assert update["result_message_id"] == ObjectId(msg_id)
    print("PASS: R-5 TaskRepository.update_status('completed')")


async def test_r6_task_update_status_failed():
    """R-6: TaskRepository.update_status(task_id, 'failed') sets error_message and updated_at."""
    mock_coll = MagicMock()
    mock_coll.update_one = AsyncMock(return_value=MagicMock(modified_count=1))
    db = {"tasks": mock_coll}

    repo = TaskRepository(db)
    t_id = str(ObjectId())
    success = await repo.update_status(t_id, "failed", error_message="Provider timeout")
    assert success is True

    call_args = mock_coll.update_one.call_args[0]
    update = call_args[1]["$set"]
    assert update["status"] == "failed"
    assert update["error_message"] == "Provider timeout"
    assert "updated_at" in update
    print("PASS: R-6 TaskRepository.update_status('failed')")


async def test_r7_and_r8_reconciliation():
    """R-7 & R-8: mark_orphaned_running_tasks_failed() updates only 'running' tasks with sentinel."""
    mock_coll = MagicMock()
    mock_coll.update_many = AsyncMock(return_value=MagicMock(modified_count=3))
    db = {"tasks": mock_coll}

    repo = TaskRepository(db)
    count = await repo.mark_orphaned_running_tasks_failed()
    assert count == 3

    mock_coll.update_many.assert_awaited_once()
    call_args = mock_coll.update_many.call_args[0]
    query, update = call_args[0], call_args[1]
    # R-7: Filter target must be strictly status: running
    assert query == {"status": "running"}
    # R-8: Sentinel error_message must be 'server_restart_interrupted'
    assert update["$set"]["status"] == "failed"
    assert update["$set"]["error_message"] == "server_restart_interrupted"
    assert "updated_at" in update["$set"]
    print("PASS: R-7 & R-8 TaskRepository.mark_orphaned_running_tasks_failed()")


async def test_r9_message_create():
    """R-9: MessageRepository.create() inserts message with conversation_id, role, content."""
    mock_coll = MagicMock()
    msg_id = ObjectId()
    conv_id = str(ObjectId())
    mock_coll.insert_one = AsyncMock(return_value=MagicMock(inserted_id=msg_id))
    db = {"messages": mock_coll}

    repo = MessageRepository(db)
    doc = await repo.create(
        conversation_id=conv_id,
        role="assistant",
        content="Here is your answer.",
        provider="gemini",
        model="gemini-3.5-flash-lite",
    )

    assert doc["_id"] == str(msg_id)
    assert doc["conversation_id"] == conv_id
    assert doc["role"] == "assistant"
    assert doc["content"] == "Here is your answer."
    assert doc["provider"] == "gemini"
    assert isinstance(doc["created_at"], datetime)
    print("PASS: R-9 MessageRepository.create()")


async def test_r10_event_append_sequence():
    """R-10: ExecutionEventRepository.append() monotonically increments sequence."""
    mock_coll = MagicMock()
    t_id = str(ObjectId())
    
    # 1st call: no prior event found -> sequence = 1
    mock_coll.find_one = AsyncMock(return_value=None)
    mock_coll.insert_one = AsyncMock(return_value=MagicMock(inserted_id=ObjectId()))
    db = {"execution_events": mock_coll}

    repo = ExecutionEventRepository(db)
    e1 = await repo.append(t_id, "intake", "node_start", "running", "Task intake started")
    assert e1["sequence"] == 1

    # 2nd call: prior event sequence is 1 -> next sequence = 2
    mock_coll.find_one = AsyncMock(return_value={"sequence": 1})
    e2 = await repo.append(t_id, "planner", "node_complete", "success", "Planning finished")
    assert e2["sequence"] == 2
    print("PASS: R-10 ExecutionEventRepository.append() sequence increment")


async def test_r11_event_append_failure_propagates():
    """R-11: ExecutionEventRepository.append() raises on write failure and does not silently swallow."""
    mock_coll = MagicMock()
    t_id = str(ObjectId())
    mock_coll.find_one = AsyncMock(return_value=None)
    mock_coll.insert_one = AsyncMock(side_effect=RuntimeError("MongoDB disk full"))
    db = {"execution_events": mock_coll}

    repo = ExecutionEventRepository(db)
    try:
        await repo.append(t_id, "intake", "node_start", "running", "Testing failure")
        assert False, "Should have raised RuntimeError"
    except RuntimeError as exc:
        assert "MongoDB disk full" in str(exc)
    print("PASS: R-11 ExecutionEventRepository.append() write failure propagates")


async def run_all_repository_tests():
    print("=== Running Repository Tests (R-1 through R-11) ===")
    await test_r1_conversation_create()
    await test_r2_conversation_get_by_id()
    await test_r3_task_create()
    await test_r4_task_update_status_running()
    await test_r5_task_update_status_completed()
    await test_r6_task_update_status_failed()
    await test_r7_and_r8_reconciliation()
    await test_r9_message_create()
    await test_r10_event_append_sequence()
    await test_r11_event_append_failure_propagates()
    print("=== ALL 11 REPOSITORY TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_all_repository_tests())
