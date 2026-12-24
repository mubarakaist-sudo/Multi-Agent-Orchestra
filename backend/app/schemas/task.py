"""Pydantic schemas and domain models for tasks, conversations, events, and planning."""
from datetime import datetime
from enum import Enum
import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class TaskStatus(str, Enum):
    """Lifecycle states of an orchestrated task."""

    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class PlannerOutput(BaseModel):
    """
    Validated, structured output from the planner LLM call.
    Enforces step boundaries and explicit system prompt and refined goal separation.
    """

    intent: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="One-sentence description of the categorized task intent",
    )
    steps: list[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Ordered list of execution steps (max 5)",
    )
    system_prompt: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Structured system instruction for the execution model",
    )
    refined_goal: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Refined user goal provided to the execution model",
    )


class TaskCreate(BaseModel):
    """Payload for submitting a new orchestrated task."""

    goal: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="The primary user goal or task prompt",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="Optional existing 24-hex ObjectId for continuing a conversation",
    )
    file_ids: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="Optional list of owned upload ObjectIds attached to this task",
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature between 0.0 and 2.0",
    )
    max_output_tokens: int = Field(
        default=2048,
        ge=1,
        le=8192,
        description="Maximum tokens generated during execution",
    )

    @field_validator("goal")
    @classmethod
    def validate_goal_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Task goal cannot be empty or whitespace only.")
        return stripped

    @field_validator("conversation_id")
    @classmethod
    def validate_conversation_id_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        stripped = v.strip()
        if not re.fullmatch(r"[0-9a-fA-F]{24}", stripped):
            raise ValueError("conversation_id must be a valid 24-character hexadecimal ObjectId.")
        return stripped


class TaskResponse(BaseModel):
    """Response returned when creating or retrieving task status and results."""

    task_id: str
    conversation_id: str
    status: TaskStatus
    goal: str
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[str] = None
    error_message: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    current_stage: Optional[str] = None
    stage_summary: Optional[str] = None


class ConversationCreate(BaseModel):
    """Payload for explicitly creating a conversation."""

    title: str = Field(..., min_length=1, max_length=500, description="Conversation title")

    @field_validator("title")
    @classmethod
    def validate_title_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Conversation title cannot be empty or whitespace only.")
        return stripped


class ConversationResponse(BaseModel):
    """Response representing a conversation record."""

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    status: str = "active"


class ExecutionEventRecord(BaseModel):
    """Data transfer representation of a persisted execution event."""

    id: Optional[str] = None
    task_id: str
    sequence: int
    component: str
    event_type: str
    status: str
    summary: str
    created_at: datetime
    duration_ms: Optional[int] = None
