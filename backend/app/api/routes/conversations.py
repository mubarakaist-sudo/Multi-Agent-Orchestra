"""API routes for persistent conversation management and message history."""
import logging
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.api.deps import get_current_user
from app.db.mongodb import mongo_manager
from app.db.repositories.conversations import ConversationRepository
from app.db.repositories.messages import MessageRepository
from app.schemas.task import ConversationCreate, ConversationResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/conversations", tags=["Conversations"])


class ConversationRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=500, description="Updated conversation title")

    @field_validator("title")
    @classmethod
    def validate_title_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Conversation title cannot be empty.")
        return stripped


@router.get("", summary="List Authenticated User Conversations")
async def list_conversations(
    limit: int = 50,
    current_user: dict = Depends(get_current_user),
):
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = ConversationRepository(db)
    msg_repo = MessageRepository(db)
    user_id = current_user["_id"]
    docs = await repo.list_recent(limit=min(limit, 100), user_id=user_id)

    results = []
    for d in docs:
        msgs = await msg_repo.get_by_conversation(d["_id"])
        preview = msgs[-1]["content"][:120] if msgs else ""
        results.append(
            {
                "id": d["_id"],
                "title": d["title"],
                "created_at": d["created_at"],
                "updated_at": d["updated_at"],
                "status": d.get("status", "active"),
                "last_message_preview": preview,
                "message_count": len(msgs),
            }
        )
    return results


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Conversation",
)
async def create_conversation(
    payload: ConversationCreate,
    current_user: dict = Depends(get_current_user),
):
    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = ConversationRepository(db)
    doc = await repo.create(title=payload.title, user_id=current_user["_id"])
    return ConversationResponse(
        id=doc["_id"],
        title=doc["title"],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
        status=doc.get("status", "active"),
    )


@router.get("/{conversation_id}", response_model=ConversationResponse, summary="Get Conversation")
async def get_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        ObjectId(conversation_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = ConversationRepository(db)
    doc = await repo.get_by_id(conversation_id)
    if not doc or doc.get("user_id") != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    return ConversationResponse(
        id=doc["_id"],
        title=doc["title"],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
        status=doc.get("status", "active"),
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse, summary="Rename Conversation")
async def rename_conversation(
    conversation_id: str,
    payload: ConversationRenameRequest,
    current_user: dict = Depends(get_current_user),
):
    try:
        ObjectId(conversation_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    try:
        await mongo_manager.ensure_connected()
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is temporarily unavailable.",
        )

    repo = ConversationRepository(db)
    updated = await repo.rename(conversation_id, payload.title, user_id=current_user["_id"])
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    return ConversationResponse(
        id=updated["_id"],
        title=updated["title"],
        created_at=updated["created_at"],
        updated_at=updated["updated_at"],
        status=updated.get("status", "active"),
    )


@router.delete("/{conversation_id}", summary="Delete Conversation")
async def delete_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        ObjectId(conversation_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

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
    msg_repo = MessageRepository(db)
    deleted = await conv_repo.delete(conversation_id, user_id=current_user["_id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    await msg_repo.delete_by_conversation(conversation_id)
    return {"message": "Conversation deleted successfully."}


@router.get("/{conversation_id}/messages", summary="Get Conversation Messages")
async def get_conversation_messages(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        ObjectId(conversation_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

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
    doc = await conv_repo.get_by_id(conversation_id)
    if not doc or doc.get("user_id") != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    msg_repo = MessageRepository(db)
    messages = await msg_repo.get_by_conversation(conversation_id)
    return [
        {
            "id": m["_id"],
            "conversation_id": m["conversation_id"],
            "role": m["role"],
            "content": m["content"],
            "created_at": m["created_at"],
        }
        for m in messages
    ]
