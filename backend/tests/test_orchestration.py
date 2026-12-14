"""Automated offline tests for LangGraph orchestration workflow (O-1 through O-16).

All tests run completely offline using mocked ModelProvider and mocked repositories.
Verifies planning validation, execution, deterministic verification checks, bounded retry,
error handling branches, and persistence.
"""
import asyncio
import json
import os
import sys
from unittest.mock import AsyncMock, MagicMock
from bson import ObjectId

# Ensure backend root is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.orchestration.graph import build_workflow
from app.orchestration.state import WorkflowState
from app.providers.base import ModelProvider, ModelResponse, ProviderError, ProviderHealthStatus


def _create_mock_repos():
    """Helper creating mock repository objects with tracked calls."""
    task_repo = MagicMock()
    task_repo.update_status = AsyncMock(return_value=True)

    msg_repo = MagicMock()
    msg_repo.create = AsyncMock(
        return_value={"_id": str(ObjectId()), "role": "assistant", "content": "Persisted message"}
    )

    event_repo = MagicMock()
    events_log = []

    async def mock_append(task_id, component, event_type, status, summary, duration_ms=None):
        seq = len(events_log) + 1
        ev = {
            "task_id": task_id,
            "sequence": seq,
            "component": component,
            "event_type": event_type,
            "status": status,
            "summary": summary,
        }
        events_log.append(ev)
        return ev

    event_repo.append = AsyncMock(side_effect=mock_append)
    event_repo.events_log = events_log

    return task_repo, msg_repo, event_repo


def _make_planner_response(intent="Explain concept", steps=None, system_prompt="Be concise", refined_goal="Explain quantum physics"):
    steps = steps or ["Analyze question", "Provide simplified analogy"]
    payload = {
        "intent": intent,
        "steps": steps,
        "system_prompt": system_prompt,
        "refined_goal": refined_goal,
    }
    return json.dumps(payload)


def _create_base_state(task_id=None, conv_id=None, goal="Explain quantum physics in simple terms."):
    return WorkflowState(
        task_id=task_id or str(ObjectId()),
        conversation_id=conv_id or str(ObjectId()),
        goal=goal,
        temperature=0.7,
        max_output_tokens=1024,
        plan=None,
        execution_messages=[],
        model_response=None,
        provider="gemini",
        model="gemini-3.5-flash-lite",
        status="queued",
        verification_passed=False,
        retry_count=0,
        error_message=None,
        result_message_id=None,
        sequence=0,
    )


# ---------------------------------------------------------------------------
# Test Suite: O-1 through O-16
# ---------------------------------------------------------------------------

async def test_o1_happy_path():
    """O-1: Happy path queued -> running -> completed; persist called; result_message_id set."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)

    # 1st call = planner, 2nd call = executor
    planner_res = ModelResponse(
        content=_make_planner_response(),
        provider="gemini",
        model="gemini-3.5-flash-lite",
        latency_ms=100,
    )
    executor_res = ModelResponse(
        content="Quantum physics studies matter and energy at the atomic and subatomic level.",
        provider="gemini",
        model="gemini-3.5-flash-lite",
        latency_ms=250,
    )
    provider.generate = AsyncMock(side_effect=[planner_res, executor_res])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "completed"
    assert final_state["verification_passed"] is True
    assert final_state["result_message_id"] is not None
    assert final_state["error_message"] is None

    # Check persistence was called
    msg_repo.create.assert_awaited_once()
    assert task_repo.update_status.await_count >= 2
    print("PASS: O-1 Happy path execution")


async def test_o2_planner_validation_success():
    """O-2: Planner output validation parses valid JSON into PlannerOutput."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    valid_json = _make_planner_response(
        intent="Summarize treaty",
        steps=["Identify participants", "List commitments"],
        system_prompt="You are a legal scholar",
        refined_goal="Summarize the Kyoto Protocol in 3 points",
    )
    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=valid_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=80),
        ModelResponse(content="The Kyoto Protocol was an international treaty committing state parties to reduce greenhouse gases.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=150),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state(goal="Summarize the Kyoto Protocol"))

    assert final_state["plan"] is not None
    assert final_state["plan"].intent == "Summarize treaty"
    assert len(final_state["plan"].steps) == 2
    assert final_state["status"] == "completed"
    print("PASS: O-2 Planner output validation succeeds")


async def test_o3_planner_malformed_json_missing_fields():
    """O-3: Planner returns JSON missing required fields -> error_handler runs; task failed."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    # Missing 'steps' and 'system_prompt'
    bad_json = json.dumps({"intent": "Only intent here"})
    provider.generate = AsyncMock(return_value=ModelResponse(
        content=bad_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50
    ))

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert "malformed" in final_state["error_message"].lower()
    task_repo.update_status.assert_awaited_with(
        task_id=final_state["task_id"], status="failed", error_message="Planning output was malformed or could not be parsed."
    )
    print("PASS: O-3 Planner malformed JSON missing fields routes to error_handler")


async def test_o4_planner_non_json_output():
    """O-4: Planner returns plain text prose instead of JSON -> parse fails -> error_handler."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    plain_text = "Sure! Here is a plan: 1. Do this, 2. Do that."
    provider.generate = AsyncMock(return_value=ModelResponse(
        content=plain_text, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=60
    ))

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert "malformed" in final_state["error_message"].lower()
    print("PASS: O-4 Planner non-JSON output caught cleanly")


async def test_o5_executor_uses_plan():
    """O-5: Execution node uses execution_messages from planner, not raw user goal."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response(
        system_prompt="CUSTOM_SYSTEM_PERSONA_XYZ",
        refined_goal="REFINED_GOAL_PROMPT_ABC",
    )
    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=70),
        ModelResponse(content="Valid execution result containing quantum physics explanation.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=120),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state(goal="Explain quantum physics concepts"))

    # Verify 2nd call to provider.generate received messages from planner
    assert provider.generate.await_count == 2
    executor_call_args = provider.generate.call_args_list[1]
    messages_passed = executor_call_args.kwargs.get("messages") or executor_call_args[1].get("messages") or executor_call_args[0][0]
    
    assert messages_passed[0].content == "CUSTOM_SYSTEM_PERSONA_XYZ"
    assert messages_passed[1].content == "REFINED_GOAL_PROMPT_ABC"
    print("PASS: O-5 Executor uses generated plan messages")


async def test_o6_empty_executor_output_retry_and_exhaust():
    """O-6: Empty executor output fails verification -> retry fires -> fails again -> task failed."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    # Planner, then Executor attempt 1 (empty), then Executor retry attempt 2 (empty)
    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="   ", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=40),
        ModelResponse(content="", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=40),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert final_state["verification_passed"] is False
    assert final_state["retry_count"] == 2
    assert "verification failed after retry" in final_state["error_message"].lower()
    print("PASS: O-6 Empty executor output retries and exhausts safely")


async def test_o7_short_output_retries_and_succeeds():
    """O-7: Short executor output (<20 chars) fails verification -> retry succeeds with valid answer."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Too short", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=40),  # < 20 chars
        ModelResponse(content="Quantum physics describes energy packets called quanta that govern the atomic universe.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=100),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state(goal="Explain quantum physics"))

    assert final_state["status"] == "completed"
    assert final_state["verification_passed"] is True
    assert final_state["retry_count"] == 1
    print("PASS: O-7 Short output retries and succeeds on attempt 2")


async def test_o8_error_echo_output_fails():
    """O-8: Response starting with 'I cannot' fails verification and is not treated as success."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="I cannot help with this request due to safety policies.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="I cannot assist with this goal.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert final_state["verification_passed"] is False
    print("PASS: O-8 Error-echo response rejected by deterministic verifier")


async def test_o9_keyword_overlap_failure():
    """O-9: Response with zero matching words from original goal fails verification."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    # Goal is about photosynthesis; response is about baking cookies
    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Baking chocolate chip cookies requires butter, flour, and sugar baked at 350 degrees.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Mix the flour thoroughly and add chocolate chips.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state(goal="Explain plant photosynthesis mechanism"))

    assert final_state["status"] == "failed"
    assert final_state["verification_passed"] is False
    print("PASS: O-9 Keyword overlap failure caught by verifier")


async def test_o10_verification_pass():
    """O-10: Output with keyword overlap, length >= 20 chars passes verification directly."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Photosynthesis is the process by which green plants convert sunlight into chemical energy.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=100),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state(goal="Explain plant photosynthesis"))

    assert final_state["status"] == "completed"
    assert final_state["verification_passed"] is True
    assert final_state["retry_count"] == 0
    print("PASS: O-10 Verification passes directly on valid response")


async def test_o11_one_retry_only_cap():
    """O-11: Verifier allows at most 1 retry (total 2 executor attempts) before failing."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="bad 1", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=40),
        ModelResponse(content="bad 2", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=40),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    # Total generate calls = 1 (planner) + 2 (executor attempt 1 + retry 1) = 3 calls
    assert provider.generate.await_count == 3
    assert final_state["status"] == "failed"
    print("PASS: O-11 Verification retry limit capped strictly at 1")


async def test_o12_provider_error_in_executor():
    """O-12: ProviderError during execution routes to error_handler and sets safe message."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    planner_json = _make_planner_response()

    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=planner_json, provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ProviderError(status_code=502, safe_message="Model provider authentication failed."),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert final_state["error_message"] == "Model provider authentication failed."
    print("PASS: O-12 ProviderError in executor handled cleanly")


async def test_o13_provider_error_in_planner():
    """O-13: ProviderError in planner node routes directly to error_handler."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    provider.generate = AsyncMock(side_effect=ProviderError(status_code=429, safe_message="Model provider rate limit exceeded."))

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert final_state["error_message"] == "Model provider rate limit exceeded."
    print("PASS: O-13 ProviderError in planner handled cleanly")


async def test_o14_mongodb_write_failure_in_persist():
    """O-14: MongoDB write failure in persist_node routes to error_handler and marks task failed."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    msg_repo.create = AsyncMock(side_effect=RuntimeError("Connection lost to MongoDB"))
    provider = MagicMock(spec=ModelProvider)

    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=_make_planner_response(), provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Valid execution answer explaining quantum physics thoroughly.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=100),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert final_state["status"] == "failed"
    assert "persistence error" in final_state["error_message"].lower()
    task_repo.update_status.assert_any_await(
        task_id=final_state["task_id"],
        status="failed",
        error_message="Internal persistence error.",
    )
    assert any(
        e["component"] == "error_handler" and e["status"] == "failed"
        for e in event_repo.events_log
    )
    print("PASS: O-14 MongoDB write failure in persist node routes to error_handler and marks task failed")


async def test_o17_intake_db_failure_skips_llm_and_routes_to_error_handler():
    """O-17: intake_node DB failure skips LLM calls and routes to error_handler marking task failed."""
    task_repo, msg_repo, event_repo = _create_mock_repos()

    async def update_status_side_effect(task_id, status, **kwargs):
        if status == "running":
            raise RuntimeError("DB write timeout")
        return True

    task_repo.update_status = AsyncMock(side_effect=update_status_side_effect)
    provider = MagicMock(spec=ModelProvider)
    provider.generate = AsyncMock()

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    final_state = await workflow.ainvoke(_create_base_state())

    assert provider.generate.await_count == 0
    assert final_state["status"] == "failed"
    assert final_state["error_message"] == "Database failure during task intake."
    task_repo.update_status.assert_any_await(
        task_id=final_state["task_id"],
        status="failed",
        error_message="Database failure during task intake.",
    )
    assert any(
        e["component"] == "error_handler" and e["status"] == "failed"
        for e in event_repo.events_log
    )
    print("PASS: O-17 intake DB failure skips LLM and routes to error_handler")


async def test_o15_status_transitions_in_order():
    """O-15: Status transitions occur in valid order (queued -> running -> completed)."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=_make_planner_response(), provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Quantum physics deals with phenomena on atomic scales.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=80),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    t_id = str(ObjectId())
    await workflow.ainvoke(_create_base_state(task_id=t_id))

    status_updates = [call.kwargs.get("status") or call[1].get("status") or call[0][1] for call in task_repo.update_status.call_args_list]
    assert status_updates == ["running", "completed"]
    print("PASS: O-15 Status transitions in order (running -> completed)")


async def test_o16_monotonic_events_logged():
    """O-16: Execution events are logged with components and monotonic sequence."""
    task_repo, msg_repo, event_repo = _create_mock_repos()
    provider = MagicMock(spec=ModelProvider)
    provider.generate = AsyncMock(side_effect=[
        ModelResponse(content=_make_planner_response(), provider="gemini", model="gemini-3.5-flash-lite", latency_ms=50),
        ModelResponse(content="Quantum physics principles explained with clarity.", provider="gemini", model="gemini-3.5-flash-lite", latency_ms=90),
    ])

    workflow = build_workflow(provider, task_repo, msg_repo, event_repo)
    await workflow.ainvoke(_create_base_state())

    logs = event_repo.events_log
    assert len(logs) >= 5
    sequences = [e["sequence"] for e in logs]
    assert sequences == list(range(1, len(logs) + 1))
    components = [e["component"] for e in logs]
    assert "intake" in components
    assert "planner" in components
    assert "executor" in components
    assert "verifier" in components
    assert "persist" in components
    print("PASS: O-16 Monotonic sequence events logged across all 5 nodes")


async def run_all_orchestration_tests():
    print("=== Running LangGraph Orchestration Tests (O-1 through O-16) ===")
    await test_o1_happy_path()
    await test_o2_planner_validation_success()
    await test_o3_planner_malformed_json_missing_fields()
    await test_o4_planner_non_json_output()
    await test_o5_executor_uses_plan()
    await test_o6_empty_executor_output_retry_and_exhaust()
    await test_o7_short_output_retries_and_succeeds()
    await test_o8_error_echo_output_fails()
    await test_o9_keyword_overlap_failure()
    await test_o10_verification_pass()
    await test_o11_one_retry_only_cap()
    await test_o12_provider_error_in_executor()
    await test_o13_provider_error_in_planner()
    await test_o14_mongodb_write_failure_in_persist()
    await test_o15_status_transitions_in_order()
    await test_o16_monotonic_events_logged()
    await test_o17_intake_db_failure_skips_llm_and_routes_to_error_handler()
    print("=== ALL 17 ORCHESTRATION TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    asyncio.run(run_all_orchestration_tests())
