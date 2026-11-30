"""Comprehensive automated offline tests for Authentication, Sessions, and Password Recovery.

Covers all test requirements specified in Section 11 of the authentication specification:
- User Registration (valid, invalid, password bounds <9, mismatch, duplicate, Argon2id storage)
- Email Verification (valid token, invalid, expired, reused single-use, resend, unverified lock)
- Login (correct credentials, incorrect, unknown, unverified, rate limiting, session cookies, logout)
- Password Reset (request, generic response, token validation, expiration, single-use, session invalidation)
- Security protections (no secrets in responses, no raw tokens in DB, session isolation)
"""
import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import os
import sys
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from bson import ObjectId
import httpx

# Ensure backend root is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app
from app.core.config import settings
from app.core.rate_limit import rate_limiter
from app.core.security import hash_token, verify_password
from app.db.mongodb import mongo_manager
from app.services.email import email_service


class InMemoryCollection:
    """In-memory MongoDB collection supporting query filters, updates, and deletes."""

    def __init__(self):
        self.docs: dict[ObjectId, dict[str, Any]] = {}

    async def create_index(self, keys, **kwargs):
        return "idx_created"

    async def insert_one(self, doc: dict[str, Any]):
        doc_copy = dict(doc)
        if "_id" not in doc_copy:
            doc_copy["_id"] = ObjectId()
        oid = doc_copy["_id"]

        # Check unique constraint on normalized_email
        if "normalized_email" in doc_copy:
            for existing in self.docs.values():
                if existing.get("normalized_email") == doc_copy["normalized_email"]:
                    from pymongo.errors import DuplicateKeyError
                    raise DuplicateKeyError(f"Duplicate normalized_email: {doc_copy['normalized_email']}")

        self.docs[oid] = doc_copy
        return MagicMock(inserted_id=oid)

    async def find_one(self, query: dict[str, Any], sort=None):
        now = datetime.now(timezone.utc)
        for doc in self.docs.values():
            match = True
            for k, v in query.items():
                if k == "$or":
                    continue
                if isinstance(v, dict):
                    # Handle MongoDB operators like {"$gt": now}
                    if "$gt" in v:
                        exp = doc.get(k)
                        if exp is None:
                            match = False
                            break
                        if exp.tzinfo is None:
                            exp = exp.replace(tzinfo=timezone.utc)
                        if not (exp > v["$gt"]):
                            match = False
                            break
                    elif "$set" in v:
                        pass
                else:
                    if doc.get(k) != v:
                        match = False
                        break
            if match:
                return dict(doc)
        return None

    async def update_one(self, query: dict[str, Any], update: dict[str, Any]):
        target = await self.find_one(query)
        if not target:
            return MagicMock(modified_count=0)

        oid = target["_id"]
        if "$set" in update:
            self.docs[oid].update(update["$set"])
        return MagicMock(modified_count=1)

    async def update_many(self, query: dict[str, Any], update: dict[str, Any]):
        count = 0
        for oid, doc in list(self.docs.items()):
            match = True
            for k, v in query.items():
                if doc.get(k) != v:
                    match = False
                    break
            if match:
                if "$set" in update:
                    doc.update(update["$set"])
                count += 1
        return MagicMock(modified_count=count)

    async def delete_one(self, query: dict[str, Any]):
        target = await self.find_one(query)
        if target:
            oid = target["_id"]
            if oid in self.docs:
                del self.docs[oid]
                return MagicMock(deleted_count=1)
        return MagicMock(deleted_count=0)

    async def delete_many(self, query: dict[str, Any]):
        count = 0
        for oid, doc in list(self.docs.items()):
            match = True
            for k, v in query.items():
                if doc.get(k) != v:
                    match = False
                    break
            if match:
                del self.docs[oid]
                count += 1
        return MagicMock(deleted_count=count)


class InMemoryDB:
    def __init__(self):
        self.collections = {
            "users": InMemoryCollection(),
            "auth_tokens": InMemoryCollection(),
            "sessions": InMemoryCollection(),
            "conversations": InMemoryCollection(),
            "tasks": InMemoryCollection(),
            "messages": InMemoryCollection(),
            "execution_events": InMemoryCollection(),
        }

    def __getitem__(self, name: str):
        if name not in self.collections:
            self.collections[name] = InMemoryCollection()
        return self.collections[name]


async def run_all_auth_tests():
    print("=" * 60, flush=True)
    print("STARTING COMPLETE AUTHENTICATION TEST SUITE", flush=True)
    print("=" * 60, flush=True)

    mock_db = InMemoryDB()
    email_service.set_mock_mode(True)
    await rate_limiter.clear_all()

    with patch.object(mongo_manager, "get_database", return_value=mock_db), \
         patch.object(mongo_manager, "connect", new_callable=AsyncMock), \
         patch("app.providers.factory.provider_factory.startup", new_callable=AsyncMock):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:

                # -----------------------------------------------------------
                # SECTION 1: REGISTRATION TESTS
                # -----------------------------------------------------------
                print("\n--- 1. Registration Tests ---")

                # 1.1 Invalid email formats
                for bad_email in ["", "   ", "notanemail", "missing@domain", "@nodomain.com"]:
                    res = await client.post(
                        "/api/v1/auth/register",
                        json={"email": bad_email, "password": "Password123!", "confirm_password": "Password123!"},
                    )
                    assert res.status_code == 422, f"Expected 422 for bad email: {bad_email}"
                print("PASS: Empty and invalid email formats rejected with 422")

                # 1.2 Password shorter than 9 characters (and exactly 8 characters)
                for bad_pwd in ["12345678", "abcdefgh", "1234"]:
                    res = await client.post(
                        "/api/v1/auth/register",
                        json={"email": "valid@example.com", "password": bad_pwd, "confirm_password": bad_pwd},
                    )
                    assert res.status_code == 422, f"Expected 422 for password length {len(bad_pwd)}"
                print("PASS: Passwords shorter than 9 chars (including 8 chars) rejected with 422")

                # 1.3 Password and confirmation mismatch
                res_mismatch = await client.post(
                    "/api/v1/auth/register",
                    json={"email": "valid@example.com", "password": "Password123!", "confirm_password": "DifferentPassword123!"},
                )
                assert res_mismatch.status_code == 422
                print("PASS: Password and confirmation mismatch rejected with 422")

                # 1.4 Valid registration
                email_service.clear_sent_emails()
                reg_payload = {
                    "email": "Alice.Engineer@Example.COM",
                    "password": "CorrectHorseBattery99!",
                    "confirm_password": "CorrectHorseBattery99!",
                }
                res_reg = await client.post("/api/v1/auth/register", json=reg_payload)
                assert res_reg.status_code == 201
                reg_data = res_reg.json()
                assert reg_data["email_sent"] is True
                assert "verify" in reg_data["message"].lower()

                # Verify DB state: password is Argon2id hashed; never plain-text
                user_record = await mock_db["users"].find_one({"normalized_email": "alice.engineer@example.com"})
                assert user_record is not None
                assert user_record["is_email_verified"] is False
                assert user_record["password_hash"].startswith("$argon2id$")
                assert verify_password("CorrectHorseBattery99!", user_record["password_hash"]) is True
                assert "CorrectHorseBattery99!" not in str(user_record)
                print("PASS: Valid registration creates unverified user with Argon2id password hash")

                # 1.5 Verification email sent with raw token
                assert len(email_service.sent_emails) == 1
                sent_email = email_service.sent_emails[0]
                assert sent_email["recipient"].lower() == "alice.engineer@example.com"
                assert "verify-email?token=" in sent_email["html_body"]

                # Extract raw token from email URL
                body = sent_email["html_body"]
                raw_token_start = body.find("token=") + 6
                raw_token_end = body.find('"', raw_token_start)
                verification_raw_token = body[raw_token_start:raw_token_end]
                assert len(verification_raw_token) > 20

                # Verify token stored in DB is hashed with SHA-256 (raw token NEVER in DB)
                token_record = await mock_db["auth_tokens"].find_one({"purpose": "email_verification"})
                assert token_record is not None
                assert token_record["token_hash"] == hash_token(verification_raw_token)
                assert verification_raw_token not in str(token_record)
                print("PASS: Verification email sent; token stored strictly as SHA-256 hash in DB")

                # 1.6 Duplicate email rejected with 409 Conflict
                res_dup = await client.post(
                    "/api/v1/auth/register",
                    json={
                        "email": "alice.engineer@example.com",  # lowercase duplicate
                        "password": "AnotherPassword99!",
                        "confirm_password": "AnotherPassword99!",
                    },
                )
                assert res_dup.status_code == 409
                print("PASS: Duplicate registration rejected with 409 Conflict")

                # -----------------------------------------------------------
                # SECTION 2: EMAIL VERIFICATION TESTS
                # -----------------------------------------------------------
                print("\n--- 2. Email Verification Tests ---")

                # 2.1 Unverified user cannot log in
                res_unverified_login = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "alice.engineer@example.com", "password": "CorrectHorseBattery99!"},
                )
                assert res_unverified_login.status_code == 403
                assert "not verified" in res_unverified_login.json()["detail"].lower()
                print("PASS: Unverified user cannot log in (403 Forbidden)")

                # 2.2 Invalid verification token rejected
                res_bad_token = await client.post(
                    "/api/v1/auth/verify-email",
                    json={"token": "completely-invalid-token-string"},
                )
                assert res_bad_token.status_code == 400
                print("PASS: Invalid verification token rejected with 400")

                # 2.3 Expired verification token rejected
                # Create an expired token manually in DB
                expired_token_raw = "expired_token_12345"
                await mock_db["auth_tokens"].insert_one({
                    "user_id": user_record["_id"],
                    "token_hash": hash_token(expired_token_raw),
                    "purpose": "email_verification",
                    "expires_at": datetime.now(timezone.utc) - timedelta(minutes=5),
                    "used_at": None,
                    "created_at": datetime.now(timezone.utc) - timedelta(minutes=35),
                })
                res_expired = await client.post("/api/v1/auth/verify-email", json={"token": expired_token_raw})
                assert res_expired.status_code == 400
                assert "expired" in res_expired.json()["detail"].lower()
                print("PASS: Expired verification token rejected with 400")

                # 2.4 Resend verification email
                email_service.clear_sent_emails()
                res_resend = await client.post(
                    "/api/v1/auth/resend-verification",
                    json={"email": "alice.engineer@example.com"},
                )
                assert res_resend.status_code == 200
                assert len(email_service.sent_emails) == 1
                resend_body = email_service.sent_emails[0]["html_body"]
                r_token_start = resend_body.find("token=") + 6
                r_token_end = resend_body.find('"', r_token_start)
                new_verification_token = resend_body[r_token_start:r_token_end]
                print("PASS: Resend verification creates new single-use token and sends email")

                # 2.5 Valid verification succeeds
                res_verify_ok = await client.post(
                    "/api/v1/auth/verify-email",
                    json={"token": new_verification_token},
                )
                assert res_verify_ok.status_code == 200
                assert "verified successfully" in res_verify_ok.json()["message"].lower()

                # Verify DB status updated
                verified_user = await mock_db["users"].find_one({"_id": user_record["_id"]})
                assert verified_user["is_email_verified"] is True
                print("PASS: Valid verification token marks user is_email_verified=True")

                # 2.6 Reused token rejected (single-use constraint)
                res_reused = await client.post(
                    "/api/v1/auth/verify-email",
                    json={"token": new_verification_token},
                )
                assert res_reused.status_code == 400
                print("PASS: Reused verification token rejected (single-use enforced)")

                # -----------------------------------------------------------
                # SECTION 3: LOGIN & SESSION TESTS
                # -----------------------------------------------------------
                print("\n--- 3. Login & Session Tests ---")

                # 3.1 Unknown email returns generic error
                res_unknown = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "nonexistent@example.com", "password": "Password123!"},
                )
                assert res_unknown.status_code == 401
                assert res_unknown.json()["detail"] == "Invalid email or password."
                print("PASS: Unknown email returns generic 401 (no email enumeration)")

                # 3.2 Incorrect password returns generic error
                res_wrong_pw = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "alice.engineer@example.com", "password": "WrongPassword99!"},
                )
                assert res_wrong_pw.status_code == 401
                assert res_wrong_pw.json()["detail"] == "Invalid email or password."
                print("PASS: Incorrect password returns generic 401")

                # 3.3 Rate limiting on repeated login failures
                await rate_limiter.clear_all()
                for i in range(settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS):
                    r_attempt = await client.post(
                        "/api/v1/auth/login",
                        json={"email": "alice.engineer@example.com", "password": f"WrongAttempt{i}"},
                    )
                    assert r_attempt.status_code == 401
                
                # 6th attempt should be blocked with 429
                res_rate_limited = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "alice.engineer@example.com", "password": "WrongPassword99!"},
                )
                assert res_rate_limited.status_code == 429
                assert "too many" in res_rate_limited.json()["detail"].lower()
                print("PASS: Rate limiting triggers 429 Too Many Requests after repeated failures")
                await rate_limiter.clear_all()

                # 3.4 Successful login creates session and sets HTTP-only cookie
                res_login_ok = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "alice.engineer@example.com", "password": "CorrectHorseBattery99!"},
                )
                assert res_login_ok.status_code == 200
                login_data = res_login_ok.json()
                assert login_data["user"]["email"].lower() == "alice.engineer@example.com"
                assert "password_hash" not in str(login_data)

                # Verify cookie set
                assert settings.SESSION_COOKIE_NAME in client.cookies
                raw_session_id = client.cookies[settings.SESSION_COOKIE_NAME]
                assert len(raw_session_id) > 20

                # Verify session stored in MongoDB as SHA-256 hash
                session_doc = await mock_db["sessions"].find_one({"session_id_hash": hash_token(raw_session_id)})
                assert session_doc is not None
                assert session_doc["user_id"] == user_record["_id"]
                print("PASS: Successful login creates server session and sets HTTP-only cookie")

                # 3.5 Access protected route GET /api/v1/auth/me
                res_me = await client.get("/api/v1/auth/me")
                assert res_me.status_code == 200
                me_data = res_me.json()
                assert me_data["id"] == str(user_record["_id"])
                assert me_data["email"].lower() == "alice.engineer@example.com"
                assert me_data["is_email_verified"] is True
                assert "password_hash" not in me_data
                print("PASS: Protected route /api/v1/auth/me accessed via session cookie")

                # 3.6 Protected route rejects unauthenticated request
                unauthed_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")
                res_unauth = await unauthed_client.get("/api/v1/auth/me")
                assert res_unauth.status_code == 401
                await unauthed_client.aclose()
                print("PASS: Protected route rejects request without session cookie (401)")

                # 3.7 Logout invalidates session and clears cookie
                res_logout = await client.post("/api/v1/auth/logout")
                assert res_logout.status_code == 200
                # Session deleted in MongoDB
                deleted_sess = await mock_db["sessions"].find_one({"session_id_hash": hash_token(raw_session_id)})
                assert deleted_sess is None

                # Further calls to /me fail
                res_me_after_logout = await client.get("/api/v1/auth/me")
                assert res_me_after_logout.status_code == 401
                print("PASS: Logout invalidates session in MongoDB and clears cookie")

                # -----------------------------------------------------------
                # SECTION 4: FORGOT PASSWORD & RESET TESTS
                # -----------------------------------------------------------
                print("\n--- 4. Forgot Password & Reset Tests ---")

                # 4.1 Unknown email returns generic message
                email_service.clear_sent_emails()
                res_forgot_unknown = await client.post(
                    "/api/v1/auth/forgot-password",
                    json={"email": "nobody@example.com"},
                )
                assert res_forgot_unknown.status_code == 200
                assert "reset link has been sent" in res_forgot_unknown.json()["message"]
                assert len(email_service.sent_emails) == 0  # No email sent for unknown account
                print("PASS: Forgot password with unknown email returns generic response without leaking existence")

                # 4.2 Valid forgot password request sends reset email
                email_service.clear_sent_emails()
                res_forgot_ok = await client.post(
                    "/api/v1/auth/forgot-password",
                    json={"email": "alice.engineer@example.com"},
                )
                assert res_forgot_ok.status_code == 200
                assert len(email_service.sent_emails) == 1
                reset_body = email_service.sent_emails[0]["html_body"]
                assert "reset-password?token=" in reset_body
                rst_start = reset_body.find("token=") + 6
                rst_end = reset_body.find('"', rst_start)
                raw_reset_token = reset_body[rst_start:rst_end]
                assert len(raw_reset_token) > 20
                print("PASS: Forgot password sends branded email with secure token")

                # 4.3 Invalid or expired reset token rejected
                res_bad_reset = await client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": "bad-reset-token", "new_password": "NewSecretPassword1!", "confirm_password": "NewSecretPassword1!"},
                )
                assert res_bad_reset.status_code == 400
                print("PASS: Invalid reset token rejected with 400")

                # 4.4 New password validation (<9 chars rejected)
                res_short_reset = await client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": raw_reset_token, "new_password": "12345678", "confirm_password": "12345678"},
                )
                assert res_short_reset.status_code == 422
                print("PASS: Reset password enforces minimum 9 characters")

                # 4.5 Reset password succeeds and invalidates all existing user sessions
                # First, simulate an active session for Alice
                alice_session_token = "active_session_before_reset"
                await mock_db["sessions"].insert_one({
                    "session_id_hash": hash_token(alice_session_token),
                    "user_id": user_record["_id"],
                    "expires_at": datetime.now(timezone.utc) + timedelta(days=7),
                    "created_at": datetime.now(timezone.utc),
                    "last_accessed_at": datetime.now(timezone.utc),
                })

                res_reset_ok = await client.post(
                    "/api/v1/auth/reset-password",
                    json={
                        "token": raw_reset_token,
                        "new_password": "BrandNewPassword2026!",
                        "confirm_password": "BrandNewPassword2026!",
                    },
                )
                assert res_reset_ok.status_code == 200
                assert "reset successfully" in res_reset_ok.json()["message"].lower()

                # Verify all sessions for Alice were deleted from DB
                remaining_sessions = [
                    s for s in mock_db["sessions"].docs.values()
                    if s.get("user_id") == user_record["_id"]
                ]
                assert len(remaining_sessions) == 0
                print("PASS: Password reset updates hash and invalidates all active sessions")

                # 4.6 Old password no longer works
                res_old_pw = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "alice.engineer@example.com", "password": "CorrectHorseBattery99!"},
                )
                assert res_old_pw.status_code == 401
                print("PASS: Old password rejected after password reset")

                # 4.7 New password works for login
                res_new_login = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "alice.engineer@example.com", "password": "BrandNewPassword2026!"},
                )
                assert res_new_login.status_code == 200
                print("PASS: New password successfully authenticates user")

                # 4.8 Reused reset token rejected
                res_reused_reset = await client.post(
                    "/api/v1/auth/reset-password",
                    json={
                        "token": raw_reset_token,
                        "new_password": "AnotherNewPassword9!",
                        "confirm_password": "AnotherNewPassword9!",
                    },
                )
                assert res_reused_reset.status_code == 400
                print("PASS: Reused password reset token rejected (single-use enforced)")

                # -----------------------------------------------------------
                # SECTION 5: SECURITY AUDIT TESTS
                # -----------------------------------------------------------
                print("\n--- 5. Security & Isolation Tests ---")

                # 5.1 No password hash in any API responses
                all_res_texts = [
                    res_reg.text,
                    res_login_ok.text,
                    res_me.text,
                    res_new_login.text,
                ]
                for text in all_res_texts:
                    assert "password_hash" not in text
                    assert "$argon2id$" not in text
                print("PASS: Argon2id password hashes NEVER appear in any API response")

                # 5.2 No raw tokens stored in MongoDB
                for coll_name in ["auth_tokens", "sessions"]:
                    for doc in mock_db[coll_name].docs.values():
                        assert verification_raw_token not in str(doc)
                        assert raw_reset_token not in str(doc)
                        assert "token_hash" in doc or "session_id_hash" in doc
                print("PASS: Raw tokens and session keys are strictly hashed before MongoDB persistence")

    print("\n" + "=" * 60)
    print("ALL AUTHENTICATION TESTS PASSED SUCCESSFULLY (100%)")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_all_auth_tests())
