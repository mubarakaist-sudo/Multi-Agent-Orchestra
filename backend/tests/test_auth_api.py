"""Offline integration tests for Firebase ID-token authentication, email verification, and ownership enforcement."""
import asyncio
import os
import sys
from unittest.mock import patch

import httpx

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.firebase_admin import (
    FirebaseConfigError,
    FirebaseServiceError,
    _parse_service_account_json,
)
from app.db.mongodb import mongo_manager
from app.main import app
from tests.test_conversation_flow import InMemoryDB


def _mock_verify(token: str) -> dict:
    if token == "valid-user-a":
        return {"uid": "firebase-uid-a", "email": "alice@example.com", "email_verified": True}
    if token == "valid-user-b":
        return {"uid": "firebase-uid-b", "email": "bob@example.com", "email_verified": True}
    if token == "unverified-user":
        return {"uid": "firebase-uid-u", "email": "unverified@example.com", "email_verified": False}
    if token == "config-error":
        raise FirebaseConfigError("Firebase server credentials are not configured.")
    if token == "service-error":
        raise FirebaseServiceError("Firebase verification service is temporarily unavailable.")
    if token == "expired-token":
        raise ValueError("Token expired")
    if token == "revoked-token":
        raise ValueError("Token revoked")
    raise ValueError("Invalid token")


async def run_all_auth_tests():
    mock_db = InMemoryDB()

    with (
        patch.object(mongo_manager, "get_database", return_value=mock_db),
        patch.object(mongo_manager, "client", True),
        patch("app.api.deps.verify_firebase_token", side_effect=_mock_verify),
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Missing token -> 401 (including AI generation routes)
            for method, path in [
                ("GET", "/api/v1/auth/me"),
                ("GET", "/api/v1/tasks"),
                ("POST", "/api/v1/tasks"),
                ("GET", "/api/v1/conversations"),
                ("POST", "/api/v1/conversations"),
                ("POST", "/api/v1/generate"),
                ("POST", "/api/v1/provider/test"),
            ]:
                res = await client.request(
                    method,
                    path,
                    json={"goal": "test", "title": "test", "prompt": "hello"},
                )
                assert res.status_code == 401, f"{method} {path} expected 401, got {res.status_code}"
            print("PASS: Unauthenticated requests (including AI generation routes) rejected with 401")

            # 2. Invalid / expired / revoked tokens -> 401
            for bad_token in ["invalid-token", "expired-token", "revoked-token"]:
                res = await client.get(
                    "/api/v1/auth/me",
                    headers={"Authorization": f"Bearer {bad_token}"},
                )
                assert res.status_code == 401
            print("PASS: Invalid, expired, and revoked tokens rejected with 401")

            # 3. Unverified email -> 403
            res_unverified = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer unverified-user"},
            )
            assert res_unverified.status_code == 403
            print("PASS: Unverified Firebase user rejected with 403")

            # 4. Missing Firebase server credentials / service unavailable -> 503
            res_cfg = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer config-error"},
            )
            assert res_cfg.status_code == 503
            res_svc = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer service-error"},
            )
            assert res_svc.status_code == 503
            print("PASS: Missing Firebase credentials and service errors fail closed with 503")

            # 5. Valid token -> 200 with verified Firebase identity
            res_me = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer valid-user-a"},
            )
            assert res_me.status_code == 200
            me_data = res_me.json()["user"]
            assert me_data["id"] == "firebase-uid-a"
            assert me_data["email"] == "alice@example.com"
            assert me_data["is_email_verified"] is True
            print("PASS: Valid Firebase ID token resolves verified user identity")

            # 6. Cross-user ownership enforcement on conversations & tasks
            res_conv = await client.post(
                "/api/v1/conversations",
                headers={"Authorization": "Bearer valid-user-a"},
                json={"title": "Alice Private Chat"},
            )
            assert res_conv.status_code == 201
            conv_id = res_conv.json()["id"]

            res_task = await client.post(
                "/api/v1/tasks",
                headers={"Authorization": "Bearer valid-user-a"},
                json={"goal": "Alice private task", "conversation_id": conv_id},
            )
            assert res_task.status_code == 202
            task_id = res_task.json()["task_id"]

            headers_b = {"Authorization": "Bearer valid-user-b"}
            assert (await client.get(f"/api/v1/conversations/{conv_id}", headers=headers_b)).status_code == 404
            assert (await client.get(f"/api/v1/tasks/{task_id}", headers=headers_b)).status_code == 404
            print("PASS: Cross-user conversation and task access blocked with 404")

    # 7. Service account JSON parsing & normalization tests
    for bad_json in ["not-json", '{"project_id": "p1"}']:
        try:
            _parse_service_account_json(bad_json)
            assert False, "Expected FirebaseConfigError"
        except FirebaseConfigError:
            pass
    parsed = _parse_service_account_json(
        '{"project_id": "p1", "client_email": "a@b.iam.gserviceaccount.com", "private_key": "line1\\\\nline2"}'
    )
    assert parsed["private_key"] == "line1\nline2"
    print("PASS: Service account JSON validation and private_key newline normalization")

    print("✅ ALL FIREBASE AUTH, EMAIL VERIFICATION, 503 FAIL-CLOSED & OWNERSHIP TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_all_auth_tests())
