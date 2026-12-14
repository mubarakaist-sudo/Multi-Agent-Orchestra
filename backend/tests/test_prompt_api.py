"""API endpoint integration tests for /api/v1/provider/health and /api/v1/generate."""
import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch
import httpx
import uvicorn

# Ensure backend directory is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app
from app.providers.base import ModelResponse, ProviderError


async def test_endpoints():
    print("=== Testing /api/v1 Endpoints ===")
    config = uvicorn.Config(app=app, host="127.0.0.1", port=8001, log_level="error")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    while not server.started:
        await asyncio.sleep(0.1)

    _auth_patch = patch(
        "app.api.deps.verify_firebase_token",
        return_value={"uid": "test-user-1", "email": "test@example.com", "email_verified": True},
    )
    _auth_patch.start()
    try:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8001",
            timeout=5.0,
            headers={"Authorization": "Bearer test-token"},
        ) as client:
            # 1. Test GET /api/v1/provider/health (Zero quota check)
            res_health = await client.get("/api/v1/provider/health")
            print("[1] GET /api/v1/provider/health:", res_health.status_code, res_health.json())
            assert res_health.status_code == 200
            data = res_health.json()
            assert data["provider"] == "gemini"
            assert data["mode"] == "configuration_only"

            # 2. Test POST /api/v1/generate with validation error (empty prompt)
            res_bad_prompt = await client.post("/api/v1/generate", json={"prompt": ""})
            print("[2] POST /api/v1/generate (empty prompt):", res_bad_prompt.status_code)
            assert res_bad_prompt.status_code == 422  # Pydantic validation error

            # 3. Test POST /api/v1/generate with invalid temperature (> 2.0)
            res_bad_temp = await client.post(
                "/api/v1/generate",
                json={"prompt": "Valid prompt", "temperature": 3.5},
            )
            print("[3] POST /api/v1/generate (invalid temp 3.5):", res_bad_temp.status_code)
            assert res_bad_temp.status_code == 422

            # 4. Test POST /api/v1/generate with invalid top_p (> 1.0)
            res_bad_top_p = await client.post(
                "/api/v1/generate",
                json={"prompt": "Valid prompt", "top_p": 1.5},
            )
            print("[4] POST /api/v1/generate (invalid top_p 1.5):", res_bad_top_p.status_code)
            assert res_bad_top_p.status_code == 422

            # 5. Test POST /api/v1/generate with mocked successful generation
            mock_res = ModelResponse(
                content="Mocked response from Gemini",
                provider="gemini",
                model="gemini-2.5-flash",
                usage={"prompt_tokens": 5, "candidate_tokens": 6, "total_tokens": 11},
                finish_reason="STOP",
                latency_ms=210,
            )
            with patch("app.providers.gemini.GeminiProvider.generate", new_callable=AsyncMock) as mock_gen:
                mock_gen.return_value = mock_res
                res_gen = await client.post(
                    "/api/v1/generate",
                    json={
                        "prompt": "Hello test prompt",
                        "system_instruction": "You are a friendly tutor.",
                        "temperature": 0.7,
                    },
                )
                print("[5] POST /api/v1/generate (mocked success):", res_gen.status_code, res_gen.json())
                assert res_gen.status_code == 200
                gen_data = res_gen.json()
                assert gen_data["content"] == "Mocked response from Gemini"
                assert gen_data["provider"] == "gemini"
                assert gen_data["latency_ms"] == 210

            # 6. Test POST /api/v1/generate with ProviderError mapping (e.g. rate limit)
            with patch("app.providers.gemini.GeminiProvider.generate", new_callable=AsyncMock) as mock_gen_err:
                mock_gen_err.side_effect = ProviderError(
                    status_code=429,
                    safe_message="Model provider rate limit or quota exceeded. Please retry in a few moments.",
                )
                res_err = await client.post("/api/v1/generate", json={"prompt": "Hello rate limit"})
                print("[6] POST /api/v1/generate (mapped 429 error):", res_err.status_code, res_err.json())
                assert res_err.status_code == 429
                assert "rate limit" in res_err.json()["error"].lower()

    finally:
        _auth_patch.stop()
        server.should_exit = True
        await server_task

    print("ALL API ENDPOINT INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(test_endpoints())
