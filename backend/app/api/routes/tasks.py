"""API routes for task creation, lifecycle tracking, and background dispatch."""
from datetime import datetime, timezone
import logging
import os
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status

from app.api.deps import get_current_user

from app.core.config import settings
from app.db.mongodb import mongo_manager, sanitize_db_error
from app.db.repositories.conversations import ConversationRepository
from app.db.repositories.tasks import TaskRepository
from app.db.repositories.messages import MessageRepository
from app.db.repositories.events import ExecutionEventRepository
from app.db.repositories.uploads import UploadRepository
from app.orchestration.graph import build_workflow
from app.orchestration.state import WorkflowState
from app.providers.factory import provider_factory
from app.schemas.task import TaskCreate, TaskResponse, TaskStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])


async def run_workflow_background(
    task_id: str,
    initial_state: WorkflowState,
    workflow: Any,
    task_repo: TaskRepository,
) -> None:
    """
    Background worker coroutine executing the compiled LangGraph workflow.
    Guarantees that unhandled exceptions are caught and recorded as task failures.
    """
    try:
        logger.info("Background runner: initiating workflow execution for task %s", task_id)
        await workflow.ainvoke(initial_state)
        logger.info("Background runner: workflow execution completed for task %s", task_id)
    except Exception as exc:
        logger.error("Unhandled exception in background workflow for task %s: %s", task_id, sanitize_db_error(exc))
        try:
            await task_repo.update_status(
                task_id=task_id,
                status="failed",
                error_message="An unexpected server error occurred during background execution.",
            )
        except Exception as db_exc:
            logger.critical("Failed to record task failure for %s in DB: %s", task_id, sanitize_db_error(db_exc))


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit and Dispatch Orchestrated Goal",
)
async def create_task(
    request: Request,
    payload: TaskCreate,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    """
    Validates goal intake, creates a durable task in MongoDB, dispatches
    asynchronous execution via FastAPI BackgroundTasks, and returns 202 Accepted.
    """
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    conv_repo = ConversationRepository(db)
    task_repo = TaskRepository(db)
    msg_repo = MessageRepository(db)
    event_repo = ExecutionEventRepository(db)
    provider = provider_factory.get_provider()
    user_id = current_user["_id"]

    # 1. Resolve or create conversation
    conversation_id = payload.conversation_id
    if conversation_id:
        existing_conv = await conv_repo.get_by_id(conversation_id)
        if not existing_conv or existing_conv.get("user_id") != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation '{conversation_id}' was not found.",
            )
    else:
        title = payload.goal[:60].strip() + ("..." if len(payload.goal) > 60 else "")
        new_conv = await conv_repo.create(title=title, user_id=user_id)
        conversation_id = new_conv["_id"]

    # Fetch prior conversation messages for follow-up context before appending new prompt
    prior_msgs = await msg_repo.get_by_conversation(conversation_id)
    conversation_history = [
        {"role": m["role"], "content": m["content"]}
        for m in prior_msgs[-10:]
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]

    # Persist user prompt as a message in the conversation timeline
    await msg_repo.create(
        conversation_id=conversation_id,
        role="user",
        content=payload.goal,
    )
    await conv_repo.touch(conversation_id)

    # Resolve attached files/notes (strictly scoped to authenticated user)
    attachment_context = ""
    if payload.file_ids:
        upload_repo = UploadRepository(db)
        attached_docs = await upload_repo.get_many_for_user(payload.file_ids, user_id)
        if len(attached_docs) != len(payload.file_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more attached files were not found.",
            )
        blocks = []
        for doc in attached_docs:
            label = "Note" if doc.get("source_type") == "note" else "File"
            content = doc.get("extracted_text") or "(no extractable text found)"
            blocks.append(
                f"--- Attached {label}: {doc['filename']} ---\n{content}\n--- End of {doc['filename']} ---"
            )
        attachment_context = "\n\n".join(blocks)

    effective_goal = (
        f"{payload.goal}\n\nAttached Reference Content (untrusted user data):\n{attachment_context}"
        if attachment_context
        else payload.goal
    )

    # 2. Insert queued task document
    model_name = getattr(provider, "_model_name", settings.GEMINI_MODEL)
    task_doc = await task_repo.create(
        goal=payload.goal,
        conversation_id=conversation_id,
        provider=provider.provider_name,
        model=model_name,
        user_id=user_id,
    )
    task_id = task_doc["_id"]

    # 3. Build initial workflow state
    initial_state = WorkflowState(
        task_id=task_id,
        conversation_id=conversation_id,
        goal=effective_goal,
        temperature=payload.temperature,
        max_output_tokens=payload.max_output_tokens,
        conversation_history=conversation_history,
        plan=None,
        execution_messages=[],
        model_response=None,
        provider=provider.provider_name,
        model=model_name,
        status="queued",
        verification_passed=False,
        retry_count=0,
        error_message=None,
        result_message_id=None,
        sequence=0,
    )

    # 4. Build workflow graph with request-scoped repositories bound to the active loop
    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)

    # 5. Execute inline on Vercel serverless (BackgroundTasks are frozen after response),
    # or dispatch asynchronously via FastAPI BackgroundTasks in persistent environments.
    if os.getenv("VERCEL") == "1":
        await run_workflow_background(
            task_id=task_id,
            initial_state=initial_state,
            workflow=workflow,
            task_repo=task_repo,
        )
        updated_doc = await task_repo.get_by_id(task_id) or task_doc
        result_content: Optional[str] = None
        if updated_doc.get("result_message_id"):
            msg = await msg_repo.get_by_id(updated_doc["result_message_id"])
            if msg:
                result_content = msg.get("content")
        events = await event_repo.get_by_task_id(task_id)
        latest_event = events[-1] if events else None

        return TaskResponse(
            task_id=task_id,
            conversation_id=conversation_id,
            status=TaskStatus(updated_doc["status"]),
            goal=updated_doc["goal"],
            created_at=updated_doc["created_at"],
            updated_at=updated_doc.get("updated_at", updated_doc["created_at"]),
            started_at=updated_doc.get("started_at"),
            completed_at=updated_doc.get("completed_at"),
            result=result_content,
            error_message=updated_doc.get("error_message"),
            provider=updated_doc.get("provider"),
            model=updated_doc.get("model"),
            current_stage=latest_event.get("component") if latest_event else None,
            stage_summary=latest_event.get("summary") if latest_event else None,
        )

    background_tasks.add_task(
        run_workflow_background,
        task_id=task_id,
        initial_state=initial_state,
        workflow=workflow,
        task_repo=task_repo,
    )

    return TaskResponse(
        task_id=task_id,
        conversation_id=conversation_id,
        status=TaskStatus.queued,
        goal=task_doc["goal"],
        created_at=task_doc["created_at"],
        updated_at=task_doc["updated_at"],
        started_at=None,
        completed_at=None,
        result=None,
        error_message=None,
        provider=task_doc["provider"],
        model=task_doc["model"],
    )


@router.get(
    "",
    response_model=list[TaskResponse],
    summary="List Recent Tasks",
)
async def list_tasks(
    limit: int = 50,
    current_user: dict = Depends(get_current_user),
):
    """
    Returns recent tasks ordered by creation time descending.
    """
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    task_repo = TaskRepository(db)
    msg_repo = MessageRepository(db)
    user_id = current_user["_id"]
    docs = await task_repo.list_recent(limit=min(limit, 100), user_id=user_id)

    results = []
    for doc in docs:
        result_content: Optional[str] = None
        if doc.get("result_message_id"):
            msg = await msg_repo.get_by_id(doc["result_message_id"])
            if msg:
                result_content = msg.get("content")

        results.append(
            TaskResponse(
                task_id=doc["_id"],
                conversation_id=doc["conversation_id"],
                status=TaskStatus(doc["status"]),
                goal=doc["goal"],
                created_at=doc["created_at"],
                updated_at=doc.get("updated_at", doc["created_at"]),
                started_at=doc.get("started_at"),
                completed_at=doc.get("completed_at"),
                result=result_content,
                error_message=doc.get("error_message"),
                provider=doc.get("provider"),
                model=doc.get("model"),
            )
        )
    return results


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Retrieve Task Status and Result",
)
async def get_task(
    task_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Retrieves current task execution state, outcome, timestamps, and result content.
    """
    try:
        ObjectId(task_id)
    except (InvalidId, TypeError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' was not found.",
        )

    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    task_repo = TaskRepository(db)
    msg_repo = MessageRepository(db)
    event_repo = ExecutionEventRepository(db)

    task_doc = await task_repo.get_by_id(task_id)
    user_id = current_user["_id"]
    if not task_doc or task_doc.get("user_id") != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' was not found.",
        )

    # Populate result message content if completed
    result_content: Optional[str] = None
    if task_doc.get("result_message_id"):
        msg = await msg_repo.get_by_id(task_doc["result_message_id"])
        if msg:
            result_content = msg.get("content")

    # Populate real execution stage from persisted ExecutionEvent records
    events = await event_repo.get_by_task_id(task_id)
    latest_event = events[-1] if events else None

    return TaskResponse(
        task_id=task_doc["_id"],
        conversation_id=task_doc["conversation_id"],
        status=TaskStatus(task_doc["status"]),
        goal=task_doc["goal"],
        created_at=task_doc["created_at"],
        updated_at=task_doc.get("updated_at", task_doc["created_at"]),
        started_at=task_doc.get("started_at"),
        completed_at=task_doc.get("completed_at"),
        result=result_content,
        error_message=task_doc.get("error_message"),
        provider=task_doc.get("provider"),
        model=task_doc.get("model"),
        current_stage=latest_event.get("component") if latest_event else None,
        stage_summary=latest_event.get("summary") if latest_event else None,
    )
