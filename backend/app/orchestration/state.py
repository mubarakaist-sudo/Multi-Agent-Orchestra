"""Typed state definitions for the LangGraph task orchestration workflow."""
from typing import Any, Optional, TypedDict
from app.schemas.task import PlannerOutput


class WorkflowState(TypedDict):
    """
    Standard typed state passed across all LangGraph nodes.
    Each node consumes this state and returns partial state updates.
    """

    # --- Immutable Inputs ---
    task_id: str
    conversation_id: str
    goal: str
    temperature: float
    max_output_tokens: int
    conversation_history: Optional[list[dict[str, str]]]

    # --- Planner Output ---
    plan: Optional[PlannerOutput]
    execution_messages: list[dict[str, Any]]

    # --- Executor Output ---
    model_response: Optional[str]
    provider: str
    model: str

    # --- Control Flow & Verification ---
    status: str
    verification_passed: bool
    retry_count: int
    error_message: Optional[str]

    # --- Persistence Output ---
    result_message_id: Optional[str]

    # --- Monotonic Sequence ---
    sequence: int
