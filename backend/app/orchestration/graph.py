"""LangGraph workflow assembly and compilation."""
import logging
from typing import Literal

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.core.config import settings
from app.db.repositories.tasks import TaskRepository
from app.db.repositories.messages import MessageRepository
from app.db.repositories.events import ExecutionEventRepository
from app.orchestration.nodes import (
    make_error_handler_node,
    make_execution_node,
    make_intake_node,
    make_persist_node,
    make_planner_node,
    make_verification_node,
)
from app.orchestration.state import WorkflowState
from app.providers.base import ModelProvider

logger = logging.getLogger(__name__)


def route_after_intake(state: WorkflowState) -> Literal["planner", "error_handler"]:
    """Route to planner on success or error_handler if intake failed."""
    if state.get("status") == "failed":
        return "error_handler"
    return "planner"


def route_after_planner(state: WorkflowState) -> Literal["executor", "error_handler"]:
    """Route to executor on success or error_handler if planning failed."""
    if state.get("status") == "failed":
        return "error_handler"
    return "executor"


def route_after_executor(state: WorkflowState) -> Literal["verifier", "error_handler"]:
    """Route to verifier on successful model response or error_handler on provider error."""
    if state.get("status") == "failed":
        return "error_handler"
    return "verifier"


def route_after_verifier(
    state: WorkflowState,
) -> Literal["persist", "executor", "error_handler"]:
    """
    Route based on verification result:
    - Passed -> persist
    - Failed with retry available -> executor (at most 1 retry)
    - Failed with retries exhausted -> error_handler
    """
    if state.get("verification_passed") is True:
        return "persist"

    if state.get("status") == "failed" or state.get("retry_count", 0) > settings.VERIFICATION_RETRY_LIMIT:
        return "error_handler"

    return "executor"


def route_after_persist(state: WorkflowState) -> Literal["error_handler", "__end__"]:
    """Route to error_handler if persistence failed, otherwise end workflow."""
    if state.get("status") == "failed":
        return "error_handler"
    return END


def build_workflow(
    provider: ModelProvider,
    task_repo: TaskRepository,
    msg_repo: MessageRepository,
    event_repo: ExecutionEventRepository,
) -> CompiledStateGraph:
    """
    Assembles and compiles the deterministic 5-node LangGraph orchestration workflow.
    Shared safely across background tasks (state is isolated per ainvoke).
    """
    graph = StateGraph(WorkflowState)

    # 1. Add workflow nodes
    graph.add_node("intake", make_intake_node(task_repo, event_repo))
    graph.add_node("planner", make_planner_node(provider, event_repo))
    graph.add_node("executor", make_execution_node(provider, event_repo))
    graph.add_node("verifier", make_verification_node(event_repo))
    graph.add_node("persist", make_persist_node(task_repo, msg_repo, event_repo))
    graph.add_node("error_handler", make_error_handler_node(task_repo, event_repo))

    # 2. Add control-flow edges
    graph.set_entry_point("intake")
    graph.add_conditional_edges(
        "intake",
        route_after_intake,
        {"planner": "planner", "error_handler": "error_handler"},
    )

    graph.add_conditional_edges(
        "planner",
        route_after_planner,
        {"executor": "executor", "error_handler": "error_handler"},
    )

    graph.add_conditional_edges(
        "executor",
        route_after_executor,
        {"verifier": "verifier", "error_handler": "error_handler"},
    )

    graph.add_conditional_edges(
        "verifier",
        route_after_verifier,
        {
            "persist": "persist",
            "executor": "executor",
            "error_handler": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "persist",
        route_after_persist,
        {"error_handler": "error_handler", END: END},
    )
    graph.add_edge("error_handler", END)

    return graph.compile()
