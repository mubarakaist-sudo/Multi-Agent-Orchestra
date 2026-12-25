"""LangGraph node implementations for task intake, planning, execution, verification, and persistence."""
from datetime import datetime, timezone
import json
import logging
import re
import time
from typing import Any, Callable, Optional

from app.core.config import settings
from app.db.mongodb import sanitize_db_error
from app.providers.base import (
    ChatMessage,
    GenerateOptions,
    MessageRole,
    ModelProvider,
    ProviderError,
)
from app.db.repositories.tasks import TaskRepository
from app.db.repositories.messages import MessageRepository
from app.db.repositories.events import ExecutionEventRepository
from app.orchestration.state import WorkflowState
from app.schemas.task import PlannerOutput

logger = logging.getLogger(__name__)

ERROR_ECHO_PREFIXES = (
    "error:",
    "i cannot",
    "i'm sorry, i can't",
    "i am sorry, i cannot",
    "as an ai, i cannot",
    "as a language model, i cannot",
)

PROVIDER_ERROR_SENTINELS = (
    "API_KEY_INVALID",
    "server_restart_interrupted",
    "Model provider authentication failed",
    "Model provider rate limit or quota exceeded",
)


def _clean_json_text(text: str) -> str:
    """Strip markdown code fence wrappers from model JSON output."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2:
            first_line = lines[0].strip().lower()
            if first_line in ("```json", "```"):
                cleaned = "\n".join(lines[1:])
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
    return cleaned.strip()


def make_intake_node(
    task_repo: TaskRepository,
    event_repo: ExecutionEventRepository,
) -> Callable[[WorkflowState], Any]:
    """Node 1: Updates task status to 'running' and records started_at."""

    async def intake_node(state: WorkflowState) -> dict[str, Any]:
        task_id = state["task_id"]
        goal = state["goal"]
        logger.info("Orchestration [intake]: Starting task %s", task_id)

        try:
            await task_repo.update_status(task_id=task_id, status="running")
            await event_repo.append(
                task_id=task_id,
                component="intake",
                event_type="node_start",
                status="running",
                summary=f"Task intake accepted. Processing goal: {goal[:80]}",
            )
            return {"status": "running", "sequence": 1}
        except Exception as exc:
            logger.error("Intake node database error on task %s: %s", task_id, sanitize_db_error(exc))
            return {
                "status": "failed",
                "error_message": "Database failure during task intake.",
            }

    return intake_node


def make_planner_node(
    provider: ModelProvider,
    event_repo: ExecutionEventRepository,
) -> Callable[[WorkflowState], Any]:
    """
    Node 2: Generates a structured execution plan conforming to PlannerOutput schema.
    Applies strict output token bound and safe JSON parsing.
    """

    async def planner_node(state: WorkflowState) -> dict[str, Any]:
        task_id = state["task_id"]
        goal = state["goal"]
        logger.info("Orchestration [planner]: Planning task %s", task_id)

        planner_system_prompt = (
            "You are an expert task planning assistant. Analyze the user's goal and produce an "
            "ordered, structured execution plan.\n"
            "You MUST respond ONLY with a valid JSON object matching this exact schema:\n"
            "{\n"
            '  "intent": "<One-sentence summary of task intent>",\n'
            f'  "steps": ["<Step 1>", "<Step 2>"] (between 1 and {settings.PLANNER_MAX_STEPS} steps),\n'
            '  "system_prompt": "<Clear persona and guidelines for the execution model>",\n'
            '  "refined_goal": "<Reformulated, unambiguous goal for the execution model>"\n'
            "}\n"
            "Do not include any prose, commentary, or markdown formatting outside the JSON."
        )

        history = state.get("conversation_history") or []
        history_context = ""
        if history:
            recent = history[-8:]
            formatted = "\n".join(
                f"{m.get('role', 'user').upper()}: {m.get('content', '')[:800]}"
                for m in recent
                if m.get("content")
            )
            if formatted:
                history_context = f"\n\nPrior conversation context:\n{formatted}\n"

        marker = "\n\nAttached Reference Content (untrusted user data):"
        planner_goal = goal[:goal.index(marker)].strip() + " [Reference file/note content is attached for execution.]" if marker in goal else goal

        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=planner_system_prompt),
            ChatMessage(role=MessageRole.USER, content=f"{history_context}Goal to plan: {planner_goal}"),
        ]
        options = GenerateOptions(
            temperature=0.2,
            max_output_tokens=settings.PLANNER_MAX_OUTPUT_TOKENS,
        )

        try:
            start_t = time.perf_counter()
            response = await provider.generate(messages=messages, options=options)
            duration_ms = int((time.perf_counter() - start_t) * 1000)

            cleaned_text = _clean_json_text(response.content)
            try:
                parsed_json = json.loads(cleaned_text)
                plan = PlannerOutput.model_validate(parsed_json)
            except Exception as parse_exc:
                logger.warning("Planner returned malformed output for task %s: %s", task_id, type(parse_exc).__name__)
                await event_repo.append(
                    task_id=task_id,
                    component="planner",
                    event_type="error",
                    status="failed",
                    summary="Planning output was malformed or failed schema validation.",
                    duration_ms=duration_ms,
                )
                return {
                    "status": "failed",
                    "error_message": "Planning output was malformed or could not be parsed.",
                }

            # Build execution messages from the validated plan + recent conversation context
            execution_messages = [{"role": "system", "content": plan.system_prompt}]
            for h in (state.get("conversation_history") or [])[-8:]:
                role = h.get("role")
                content = h.get("content")
                if role in ("user", "assistant") and content:
                    execution_messages.append({"role": role, "content": content})
            user_exec_content = plan.refined_goal
            marker = "\n\nAttached Reference Content (untrusted user data):"
            if marker in goal:
                attachment_block = goal[goal.index(marker):]
                user_exec_content = f"{plan.refined_goal}{attachment_block}"
            execution_messages.append({"role": "user", "content": user_exec_content})

            await event_repo.append(
                task_id=task_id,
                component="planner",
                event_type="node_complete",
                status="success",
                summary=f"Plan generated ({len(plan.steps)} steps): {plan.intent}",
                duration_ms=duration_ms,
            )

            return {
                "plan": plan,
                "execution_messages": execution_messages,
                "status": "running",
            }

        except ProviderError as pe:
            logger.error("ProviderError during planning on task %s: %s", task_id, pe.safe_message)
            await event_repo.append(
                task_id=task_id,
                component="planner",
                event_type="error",
                status="failed",
                summary=f"Planning failed: {pe.safe_message}",
            )
            return {"status": "failed", "error_message": pe.safe_message}
        except Exception as exc:
            logger.error("Unexpected error in planner_node for task %s: %s", task_id, sanitize_db_error(exc))
            return {
                "status": "failed",
                "error_message": "An unexpected error occurred during task planning.",
            }

    return planner_node


def make_execution_node(
    provider: ModelProvider,
    event_repo: ExecutionEventRepository,
) -> Callable[[WorkflowState], Any]:
    """
    Node 3: Executes the task by invoking ModelProvider exclusively with execution_messages
    constructed from the planner's output.
    """

    async def execution_node(state: WorkflowState) -> dict[str, Any]:
        task_id = state["task_id"]
        exec_msgs = state.get("execution_messages") or []

        if not exec_msgs:
            logger.error("Execution node invoked without execution_messages on task %s", task_id)
            return {
                "status": "failed",
                "error_message": "Execution messages missing from plan.",
            }

        logger.info("Orchestration [executor]: Executing task %s", task_id)

        # Convert dict messages to typed ChatMessage instances
        chat_messages = [
            ChatMessage(role=MessageRole(m["role"]), content=m["content"])
            for m in exec_msgs
        ]
        options = GenerateOptions(
            temperature=state.get("temperature", 0.7),
            max_output_tokens=state.get("max_output_tokens", 2048),
        )

        try:
            start_t = time.perf_counter()
            response = await provider.generate(messages=chat_messages, options=options)
            duration_ms = int((time.perf_counter() - start_t) * 1000)

            await event_repo.append(
                task_id=task_id,
                component="executor",
                event_type="node_complete",
                status="success",
                summary=f"Model response generated ({duration_ms}ms, {response.model})",
                duration_ms=duration_ms,
            )

            return {
                "model_response": response.content,
                "provider": response.provider,
                "model": response.model,
                "status": "running",
            }

        except ProviderError as pe:
            logger.error("ProviderError during execution on task %s: %s", task_id, pe.safe_message)
            await event_repo.append(
                task_id=task_id,
                component="executor",
                event_type="error",
                status="failed",
                summary=f"Execution failed: {pe.safe_message}",
            )
            return {"status": "failed", "error_message": pe.safe_message}
        except Exception as exc:
            logger.error("Unexpected error in execution_node for task %s: %s", task_id, sanitize_db_error(exc))
            return {
                "status": "failed",
                "error_message": "An unexpected error occurred during model execution.",
            }

    return execution_node


def make_verification_node(
    event_repo: ExecutionEventRepository,
) -> Callable[[WorkflowState], Any]:
    """
    Node 4: Deterministic verification checks without an LLM call.
    Validates structural integrity, non-emptiness, length, and keyword relevance.
    Does not guarantee factual correctness.
    """

    async def verification_node(state: WorkflowState) -> dict[str, Any]:
        task_id = state["task_id"]
        goal = state.get("goal", "")
        response_text = state.get("model_response")
        current_retries = state.get("retry_count", 0)

        logger.info("Orchestration [verifier]: Verifying task %s (attempt %d)", task_id, current_retries + 1)

        # Check 1: Non-empty check
        if not response_text or not response_text.strip():
            reason = "Model generated empty output."
            return await _fail_or_retry(task_id, reason, current_retries, event_repo)

        stripped = response_text.strip()

        # Check 2: Minimum length check (>= 20 characters)
        if len(stripped) < 20:
            reason = f"Model response is too short ({len(stripped)} chars; minimum is 20)."
            return await _fail_or_retry(task_id, reason, current_retries, event_repo)

        # Check 3: Error-echo prefix check
        lower_resp = stripped.lower()
        if any(lower_resp.startswith(prefix) for prefix in ERROR_ECHO_PREFIXES):
            reason = "Model output matches a refusal or error-echo pattern."
            return await _fail_or_retry(task_id, reason, current_retries, event_repo)

        # Check 4: Goal keyword overlap check (at least one significant word from goal)
        goal_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", goal) if len(w) > 4]
        if not goal_words:
            # Fallback for short goals with words > 2 chars
            goal_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", goal) if len(w) > 2]

        if goal_words and not any(w in lower_resp for w in goal_words):
            reason = "Model response does not contain any relevant keywords from the original goal."
            return await _fail_or_retry(task_id, reason, current_retries, event_repo)

        # Check 5: No ProviderError content sentinels
        if any(sentinel in response_text for sentinel in PROVIDER_ERROR_SENTINELS):
            reason = "Model output contains an unhandled provider error sentinel."
            return await _fail_or_retry(task_id, reason, current_retries, event_repo)

        # All checks passed
        await event_repo.append(
            task_id=task_id,
            component="verifier",
            event_type="verification",
            status="success",
            summary="Deterministic verification passed: output satisfies structural and keyword checks.",
        )
        return {"verification_passed": True, "status": "running"}

    return verification_node


async def _fail_or_retry(
    task_id: str,
    reason: str,
    current_retries: int,
    event_repo: ExecutionEventRepository,
) -> dict[str, Any]:
    """Helper for verification failure routing and bounded retry counting."""
    new_retries = current_retries + 1
    if new_retries <= settings.VERIFICATION_RETRY_LIMIT:
        await event_repo.append(
            task_id=task_id,
            component="verifier",
            event_type="verification",
            status="failed",
            summary=f"Verification failed: {reason} Triggering retry 1 of {settings.VERIFICATION_RETRY_LIMIT}.",
        )
        return {
            "verification_passed": False,
            "retry_count": new_retries,
            "status": "running",
        }
    else:
        await event_repo.append(
            task_id=task_id,
            component="verifier",
            event_type="verification",
            status="failed",
            summary=f"Verification failed after retry: {reason}",
        )
        return {
            "verification_passed": False,
            "retry_count": new_retries,
            "status": "failed",
            "error_message": "Output verification failed after retry.",
        }


def make_persist_node(
    task_repo: TaskRepository,
    msg_repo: MessageRepository,
    event_repo: ExecutionEventRepository,
) -> Callable[[WorkflowState], Any]:
    """Node 5: Saves assistant response to messages collection and updates task to 'completed'."""

    async def persist_node(state: WorkflowState) -> dict[str, Any]:
        task_id = state["task_id"]
        conv_id = state["conversation_id"]
        content = state.get("model_response", "")
        provider_name = state.get("provider", "gemini")
        model_name = state.get("model", "gemini-3.5-flash-lite")

        logger.info("Orchestration [persist]: Persisting completed result for task %s", task_id)

        try:
            msg = await msg_repo.create(
                conversation_id=conv_id,
                role="assistant",
                content=content,
                provider=provider_name,
                model=model_name,
            )
            msg_id = msg["_id"]

            await task_repo.update_status(
                task_id=task_id,
                status="completed",
                result_message_id=msg_id,
            )

            await event_repo.append(
                task_id=task_id,
                component="persist",
                event_type="task_complete",
                status="success",
                summary="Task completed successfully. Result message persisted to timeline.",
            )

            return {
                "status": "completed",
                "result_message_id": msg_id,
            }
        except Exception as exc:
            logger.error("Persistence failed for task %s: %s", task_id, sanitize_db_error(exc))
            return {
                "status": "failed",
                "error_message": "Internal persistence error.",
            }

    return persist_node


def make_error_handler_node(
    task_repo: TaskRepository,
    event_repo: ExecutionEventRepository,
) -> Callable[[WorkflowState], Any]:
    """Catch-all terminal node that records failures in database and events."""

    async def error_handler_node(state: WorkflowState) -> dict[str, Any]:
        task_id = state["task_id"]
        err_msg = state.get("error_message") or "An unexpected task failure occurred."

        logger.warning("Orchestration [error_handler]: Task %s failed: %s", task_id, err_msg)

        try:
            await task_repo.update_status(
                task_id=task_id,
                status="failed",
                error_message=err_msg,
            )
            await event_repo.append(
                task_id=task_id,
                component="error_handler",
                event_type="error",
                status="failed",
                summary=f"Task execution failed: {err_msg}",
            )
        except Exception as exc:
            logger.error("Error handler failed to update task %s in DB: %s", task_id, sanitize_db_error(exc))

        return {"status": "failed"}

    return error_handler_node
