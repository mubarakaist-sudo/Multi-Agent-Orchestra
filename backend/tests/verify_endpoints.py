"""Integration verification script for Slice 1.1 health endpoints."""
import asyncio
import datetime
import struct
import bson
import httpx

from app.main import app
import uvicorn

active_writers = set()


async def handle_mongo_wire_client(reader, writer):
    """Minimal MongoDB wire-protocol server handling hello and ping."""
    active_writers.add(writer)
    req_counter = 1000
    try:
        while True:
            header_bytes = await reader.readexactly(16)
            msg_len, req_id, resp_to, opcode = struct.unpack('<iiii', header_bytes)
            rest = await reader.readexactly(msg_len - 16)
            doc = bson.BSON(rest[5:]).decode()

            req_counter += 1
            if 'ping' in doc:
                res_doc = {'ok': 1.0}
            else:
                res_doc = {
                    'isWritablePrimary': True,
                    'maxBsonObjectSize': 16777216,
                    'maxMessageSizeBytes': 48000000,
                    'maxWriteBatchSize': 100000,
                    'localTime': datetime.datetime.now(datetime.timezone.utc),
                    'logicalSessionTimeoutMinutes': 30,
                    'minWireVersion': 0,
                    'maxWireVersion': 21,
                    'readOnly': False,
                    'ok': 1.0,
                }
            res_bson = bson.encode(res_doc)
            body = b'\x00' + res_bson
            out_header = struct.pack('<iiiiI', 20 + len(body), req_counter, req_id, 2013, 0)
            writer.write(out_header + body)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionResetError):
        pass
    finally:
        active_writers.discard(writer)
        try:
            writer.close()
        except Exception:
            pass


async def run_verification():
    print("=== Step 1: Starting Mock MongoDB on port 27017 ===", flush=True)
    mongo_server = await asyncio.start_server(handle_mongo_wire_client, '127.0.0.1', 27017)

    print("=== Step 2: Starting FastAPI Uvicorn Server on port 8000 ===", flush=True)
    config = uvicorn.Config(app=app, host="127.0.0.1", port=8000, log_level="error")
    uvicorn_server = uvicorn.Server(config)
    server_task = asyncio.create_task(uvicorn_server.serve())

    # Wait for uvicorn to start
    while not uvicorn_server.started:
        await asyncio.sleep(0.1)

    print("=== Step 3: Probing Endpoints over HTTP ===", flush=True)
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
        # Test 1: GET /health
        res_health = await client.get("/health")
        print("\n[PROBE 1] GET /health:", flush=True)
        print(f"Status Code: {res_health.status_code}", flush=True)
        print(f"Body: {res_health.json()}", flush=True)
        assert res_health.status_code == 200
        assert res_health.json()["status"] == "ok"

        # Test 2: GET /health/ready (Connected)
        res_ready = await client.get("/health/ready")
        print("\n[PROBE 2] GET /health/ready (with MongoDB running):", flush=True)
        print(f"Status Code: {res_ready.status_code}", flush=True)
        print(f"Body: {res_ready.json()}", flush=True)
        assert res_ready.status_code == 200
        assert res_ready.json()["status"] == "ready"
        assert res_ready.json()["database"] == "connected"

    print("\n=== Step 4: Testing Readiness Failure (Stopping MongoDB) ===", flush=True)
    mongo_server.close()
    for w in list(active_writers):
        try:
            w.close()
        except Exception:
            pass

    print("MongoDB stopped. Probing /health/ready again (expecting 503)...", flush=True)

    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
        res_unready = await client.get("/health/ready")
        print("\n[PROBE 3] GET /health/ready (with MongoDB stopped):", flush=True)
        print(f"Status Code: {res_unready.status_code}", flush=True)
        print(f"Body: {res_unready.json()}", flush=True)
        assert res_unready.status_code == 503
        assert res_unready.json()["status"] == "unhealthy"
        assert res_unready.json()["database"] == "disconnected"

    print("\n=== Step 5: Shutting down FastAPI Uvicorn Server ===", flush=True)
    uvicorn_server.should_exit = True
    await server_task
    print("Verification complete: All assertions passed successfully!", flush=True)


if __name__ == "__main__":
    asyncio.run(run_verification())
