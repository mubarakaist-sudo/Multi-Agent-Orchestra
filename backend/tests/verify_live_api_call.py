"""End-to-end live test verifying HTTP POST /api/v1/generate with real Gemini API call."""
import asyncio
import httpx
import uvicorn
from app.main import app


async def main():
    print("=== Starting FastAPI server on port 8000 for E2E verification ===")
    config = uvicorn.Config(app=app, host="127.0.0.1", port=8000, log_level="warning")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    while not server.started:
        await asyncio.sleep(0.1)

    try:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=30.0) as client:
            # 1. Zero-quota Provider Health Check
            res_health = await client.get("/api/v1/provider/health")
            print("\n[PROBE 1] GET /api/v1/provider/health:")
            print(f"Status: {res_health.status_code}")
            print(f"Data: {res_health.json()}")
            assert res_health.status_code == 200
            assert res_health.json()["is_ready"] is True

            # 2. Real Prompt Generation Call
            payload = {
                "prompt": "What are the three primary colors in traditional art? Respond in one short sentence.",
                "system_instruction": "You are a concise art tutor.",
                "temperature": 0.2,
                "max_output_tokens": 50,
            }
            print("\n[PROBE 2] POST /api/v1/generate (Real Gemini Inference):")
            res_gen = await client.post("/api/v1/generate", json=payload)
            print(f"Status: {res_gen.status_code}")
            data = res_gen.json()
            print("Response Data:")
            print(f"  Content: {data.get('content')}")
            print(f"  Provider: {data.get('provider')}")
            print(f"  Model: {data.get('model')}")
            print(f"  Latency: {data.get('latency_ms')} ms")
            print(f"  Usage: {data.get('usage')}")
            print(f"  Finish Reason: {data.get('finish_reason')}")

            assert res_gen.status_code == 200
            assert data["provider"] == "gemini"
            assert data["model"] == "gemini-3.5-flash-lite"
            assert data["latency_ms"] > 0
            assert data["usage"]["total_tokens"] > 0
            assert len(data["content"]) > 0
            print("\nLive prompt inference verified successfully!")

    finally:
        server.should_exit = True
        await server_task


if __name__ == "__main__":
    asyncio.run(main())
