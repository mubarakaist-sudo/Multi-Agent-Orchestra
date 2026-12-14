"""Automated unit tests for GeminiProvider (Offline / Mocked).

These tests run completely offline and do NOT require a real Gemini API key.
"""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import sys
import threading
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure backend directory is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from google.genai import errors, types

from app.providers.base import (
    ChatMessage,
    GenerateOptions,
    MessageRole,
    ModelResponse,
    ProviderError,
    ProviderHealthStatus,
)
from app.providers.gemini import GeminiProvider


def test_system_instruction_and_dialogue_conversion():
    """Verify SYSTEM messages map to config.system_instruction and USER/ASSISTANT map to contents."""
    provider = GeminiProvider(api_key="mock_key", model_name="gemini-2.5-flash")

    messages = [
        ChatMessage(role=MessageRole.SYSTEM, content="You are a helpful coding tutor."),
        ChatMessage(role=MessageRole.USER, content="How do I declare a variable in Python?"),
        ChatMessage(role=MessageRole.ASSISTANT, content="You use variable_name = value."),
        ChatMessage(role=MessageRole.USER, content="Show an example."),
    ]
    options = GenerateOptions(temperature=0.5, max_output_tokens=512, top_p=0.9)

    contents, config = provider._prepare_request_payload(messages, options)

    # 1. System instruction verification
    assert config.system_instruction == "You are a helpful coding tutor."
    assert config.temperature == 0.5
    assert config.max_output_tokens == 512
    assert config.top_p == 0.9

    # 2. Conversational contents verification
    assert len(contents) == 3
    assert contents[0].role == "user"
    assert contents[0].parts[0].text == "How do I declare a variable in Python?"
    assert contents[1].role == "model"
    assert contents[1].parts[0].text == "You use variable_name = value."
    assert contents[2].role == "user"
    assert contents[2].parts[0].text == "Show an example."


def test_empty_content_validation():
    """Verify that empty dialogue raises a 400 ProviderError."""
    provider = GeminiProvider(api_key="mock_key")
    messages = [
        ChatMessage(role=MessageRole.SYSTEM, content="System prompt only, no user message."),
    ]
    try:
        provider._prepare_request_payload(messages)
        assert False, "Should have raised ProviderError"
    except ProviderError as exc:
        assert exc.status_code == 400
        assert "empty" in exc.safe_message.lower()


async def test_generate_success_mocked():
    """Verify generate() processes mocked SDK responses and extracts token metrics."""
    provider = GeminiProvider(api_key="test_mock_api_key_12345", model_name="gemini-2.5-flash")

    # Mock the response structure
    mock_response = MagicMock()
    mock_response.text = "Python variables are created upon assignment."
    mock_response.candidates = [MagicMock(finish_reason="STOP")]
    mock_response.usage_metadata = MagicMock(
        prompt_token_count=15,
        candidates_token_count=8,
        total_token_count=23,
    )

    # Mock client and aio.models.generate_content
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
    provider._client = mock_client

    messages = [ChatMessage(role=MessageRole.USER, content="What is a variable?")]
    result = await provider.generate(messages)

    assert isinstance(result, ModelResponse)
    assert result.content == "Python variables are created upon assignment."
    assert result.provider == "gemini"
    assert result.model == "gemini-2.5-flash"
    assert result.usage == {"prompt_tokens": 15, "candidate_tokens": 8, "total_tokens": 23}
    assert result.finish_reason == "STOP"
    assert result.latency_ms >= 0


async def test_auth_error_sanitization():
    """Verify 401/403 API errors are mapped to safe 502 without leaking secrets."""
    provider = GeminiProvider(api_key="secret_token_never_leak", model_name="gemini-2.5-flash")

    # Create an APIError simulating invalid key
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(
        side_effect=errors.APIError(403, "API_KEY_INVALID: The provided key is invalid", {})
    )
    provider._client = mock_client

    messages = [ChatMessage(role=MessageRole.USER, content="Hello")]

    try:
        await provider.generate(messages)
        assert False, "Should have raised ProviderError"
    except ProviderError as exc:
        assert exc.status_code == 502
        assert "authentication failed" in exc.safe_message.lower()
        # Verify secret was NEVER leaked into the safe message
        assert "secret_token_never_leak" not in exc.safe_message


async def test_rate_limit_error_mapping():
    """Verify 429 quota exhaustion is mapped to HTTP 429."""
    provider = GeminiProvider(api_key="mock_key", model_name="gemini-2.5-flash")

    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(
        side_effect=errors.APIError(429, "RESOURCE_EXHAUSTED: Rate limit exceeded", {})
    )
    provider._client = mock_client

    messages = [ChatMessage(role=MessageRole.USER, content="Hello")]

    try:
        await provider.generate(messages)
        assert False, "Should have raised ProviderError"
    except ProviderError as exc:
        assert exc.status_code == 429
        assert "rate limit" in exc.safe_message.lower()


async def test_timeout_error_mapping():
    """Verify asyncio.TimeoutError is mapped to HTTP 504 Gateway Timeout."""
    provider = GeminiProvider(api_key="mock_key", model_name="gemini-2.5-flash", timeout_seconds=1)

    async def slow_mock(*args, **kwargs):
        await asyncio.sleep(2)
        return MagicMock()

    mock_client = MagicMock()
    mock_client.aio.models.generate_content = slow_mock
    provider._client = mock_client

    messages = [ChatMessage(role=MessageRole.USER, content="Hello")]

    try:
        await provider.generate(messages)
        assert False, "Should have raised ProviderError"
    except ProviderError as exc:
        assert exc.status_code == 504
        assert "timed out" in exc.safe_message.lower()


async def test_health_check_zero_quota():
    """Verify health_check() runs locally without making upstream network calls."""
    # When unconfigured
    provider_unconfigured = GeminiProvider(api_key="")
    status_unconfigured = await provider_unconfigured.health_check()
    assert isinstance(status_unconfigured, ProviderHealthStatus)
    assert status_unconfigured.is_ready is False
    assert status_unconfigured.mode == "configuration_only"

    # When configured with valid key format
    provider_configured = GeminiProvider(api_key="AIzaSyDummyKeyForTesting")
    status_configured = await provider_configured.health_check()
    assert status_configured.is_ready is True
    assert status_configured.mode == "configuration_only"


async def test_client_lifecycle_close():
    """Verify close() cleanly awaits client.aio.aclose()."""
    provider = GeminiProvider(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.aclose = AsyncMock()
    provider._client = mock_client

    await provider.close()
    mock_client.aio.aclose.assert_awaited_once()
    assert provider._client is None


def test_cross_loop_keepalive_rebind_and_mock_preservation():
    """Verify GeminiProvider cleanly rebinds genai.Client across closed loops with HTTP/1.1 keep-alive and preserves MagicMock."""

    class _KeepAliveGeminiHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length:
                self.rfile.read(length)
            body = json.dumps({
                "candidates": [
                    {
                        "content": {"role": "model", "parts": [{"text": "ok"}]},
                        "finishReason": "STOP",
                    }
                ]
            }).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    class _DaemonThreadingHTTPServer(ThreadingHTTPServer):
        daemon_threads = True

    server = _DaemonThreadingHTTPServer(("127.0.0.1", 0), _KeepAliveGeminiHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    RealHttpOptions = types.HttpOptions

    def _local_http_options(*args, **kwargs):
        kwargs.setdefault("base_url", f"http://127.0.0.1:{port}")
        return RealHttpOptions(*args, **kwargs)

    provider = GeminiProvider(api_key="test-cross-loop-key", model_name="gemini-2.5-flash")
    messages = [ChatMessage(role=MessageRole.USER, content="ping")]

    try:
        with patch("app.providers.gemini.types.HttpOptions", side_effect=_local_http_options):
            loop1 = asyncio.new_event_loop()
            try:
                res1 = loop1.run_until_complete(provider.generate(messages))
                assert res1.content == "ok"
                client1 = provider._client
                assert client1 is not None
                pool = client1._api_client._async_httpx_client._transport._pool
                assert len(pool.connections) == 1
            finally:
                loop1.close()

            async def _run_on_loop2():
                res2 = await provider.generate(messages)
                assert res2.content == "ok"
                client2 = provider._client
                assert client2 is not None and client2 is not client1
                await provider.close()
                assert provider._client is None

            asyncio.run(_run_on_loop2())
    finally:
        server.shutdown()
        server.server_close()

    # Verify MagicMock injected _client is NOT overwritten by startup() / generate()
    mock_provider = GeminiProvider(api_key="test-mock-key", model_name="gemini-2.5-flash")
    mock_resp = MagicMock()
    mock_resp.text = "mocked-ok"
    mock_resp.candidates = [MagicMock(finish_reason="STOP")]
    mock_resp.usage_metadata = None
    injected_mock = MagicMock()
    injected_mock.aio.models.generate_content = AsyncMock(return_value=mock_resp)
    mock_provider._client = injected_mock

    async def _verify_mock_preserved():
        await mock_provider.startup()
        assert mock_provider._client is injected_mock
        out = await mock_provider.generate(messages)
        assert out.content == "mocked-ok"
        assert mock_provider._client is injected_mock

    asyncio.run(_verify_mock_preserved())


async def run_all_tests():
    """Runner script for direct python execution."""
    print("Running automated offline GeminiProvider tests...")
    test_system_instruction_and_dialogue_conversion()
    test_empty_content_validation()
    await test_generate_success_mocked()
    await test_auth_error_sanitization()
    await test_rate_limit_error_mapping()
    await test_timeout_error_mapping()
    await test_health_check_zero_quota()
    await test_client_lifecycle_close()
    print("ALL 8 ASYNC AUTOMATED OFFLINE UNIT TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
    test_cross_loop_keepalive_rebind_and_mock_preservation()
    print("ALL 9 AUTOMATED OFFLINE UNIT TESTS PASSED!")
