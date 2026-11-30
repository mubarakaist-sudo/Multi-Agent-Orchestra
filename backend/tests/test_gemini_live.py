"""Opt-in live integration test for GeminiProvider.

Requires real GEMINI_API_KEY and RUN_LIVE_GEMINI_TEST=true.
"""
import asyncio
import os

from app.core.config import settings
from app.providers.base import ChatMessage, GenerateOptions, MessageRole
from app.providers.gemini import GeminiProvider


async def run_live_test():
    run_live = os.getenv("RUN_LIVE_GEMINI_TEST", "false").lower() in ("true", "1", "yes")

    if not run_live:
        print("OPT-IN LIVE TEST SKIPPED.")
        print("To enable, run with: RUN_LIVE_GEMINI_TEST=true and set GEMINI_API_KEY in backend/.env")
        return

    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your_gemini_api_key_here":
        print("CANNOT RUN LIVE TEST: GEMINI_API_KEY is empty or placeholder in backend/.env")
        return

    print(f"Executing opt-in live test against Gemini model '{settings.GEMINI_MODEL}'...")
    provider = GeminiProvider(
        api_key=settings.GEMINI_API_KEY,
        model_name=settings.GEMINI_MODEL,
        timeout_seconds=settings.MODEL_TIMEOUT_SECONDS,
    )
    await provider.startup()

    try:
        # 1. Test live metadata connection
        conn_info = await provider.test_connection()
        print(f"Live connectivity confirmed! Model: {conn_info.get('model')}, Latency: {conn_info.get('latency_ms')}ms")

        # 2. Test generation
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant. Keep responses under 10 words."),
            ChatMessage(role=MessageRole.USER, content="Say 'Gemini Provider is working!'"),
        ]
        options = GenerateOptions(temperature=0.2, max_output_tokens=30)
        res = await provider.generate(messages, options)
        print("Live Generation Result:")
        print(f"Content: {res.content}")
        print(f"Provider: {res.provider}, Model: {res.model}")
        print(f"Latency: {res.latency_ms}ms, Usage: {res.usage}")
        assert "working" in res.content.lower() or "gemini" in res.content.lower()
        print("LIVE GEMINI TEST PASSED!")
    finally:
        await provider.close()


if __name__ == "__main__":
    asyncio.run(run_live_test())
