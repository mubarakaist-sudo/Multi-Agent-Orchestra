"""Offline integration tests for file uploads (TXT, CSV, DOCX, XLSX), notes, and task integration."""
import asyncio
import io
import os
import sys
from unittest.mock import patch

import httpx

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.mongodb import mongo_manager
from app.main import app
from tests.test_conversation_flow import InMemoryDB


def _mock_verify(token: str) -> dict:
    if token == "valid-user-a":
        return {"uid": "uid-a", "email": "alice@example.com", "email_verified": True}
    if token == "valid-user-b":
        return {"uid": "uid-b", "email": "bob@example.com", "email_verified": True}
    raise ValueError("Invalid token")


def _make_docx_bytes(text: str) -> bytes:
    from docx import Document

    buf = io.BytesIO()
    doc = Document()
    doc.add_paragraph(text)
    doc.save(buf)
    return buf.getvalue()


def _make_xlsx_bytes() -> bytes:
    from openpyxl import Workbook

    buf = io.BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Product", "Revenue"])
    ws.append(["Widget", 1200])
    wb.save(buf)
    return buf.getvalue()


async def run_uploads_tests():
    mock_db = InMemoryDB()
    headers_a = {"Authorization": "Bearer valid-user-a"}
    headers_b = {"Authorization": "Bearer valid-user-b"}

    with (
        patch.object(mongo_manager, "get_database", return_value=mock_db),
        patch.object(mongo_manager, "client", True),
        patch("app.api.deps.verify_firebase_token", side_effect=_mock_verify),
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Unauthenticated upload -> 401
            res = await client.post("/api/v1/uploads", files={"file": ("a.txt", b"hello", "text/plain")})
            assert res.status_code == 401
            print("PASS: Unauthenticated upload rejected with 401")

            # 2. Unsupported legacy extension -> 400
            res = await client.post(
                "/api/v1/uploads",
                headers=headers_a,
                files={"file": ("old.doc", b"binary", "application/msword")},
            )
            assert res.status_code == 400
            print("PASS: Legacy .doc rejected with 400")

            # 3. TXT upload -> 201
            res = await client.post(
                "/api/v1/uploads",
                headers=headers_a,
                files={"file": ("notes.txt", b"Project deadline is Friday.", "text/plain")},
            )
            assert res.status_code == 201
            txt_id = res.json()["id"]
            assert res.json()["char_count"] > 0
            print("PASS: TXT upload & extraction succeeded")

            # 4. CSV upload -> 201
            res = await client.post(
                "/api/v1/uploads",
                headers=headers_a,
                files={"file": ("data.csv", b"name,score\nAlice,95\nBob,88\n", "text/csv")},
            )
            assert res.status_code == 201
            print("PASS: CSV upload & extraction succeeded")

            # 5. DOCX upload -> 201
            docx_bytes = _make_docx_bytes("Confidential quarterly summary.")
            res = await client.post(
                "/api/v1/uploads",
                headers=headers_a,
                files={
                    "file": (
                        "report.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            assert res.status_code == 201
            docx_id = res.json()["id"]
            detail = await client.get(f"/api/v1/uploads/{docx_id}", headers=headers_a)
            assert "Confidential quarterly summary." in detail.json()["extracted_text"]
            print("PASS: DOCX upload & extraction succeeded")

            # 6. XLSX upload -> 201
            xlsx_bytes = _make_xlsx_bytes()
            res = await client.post(
                "/api/v1/uploads",
                headers=headers_a,
                files={
                    "file": (
                        "sales.xlsx",
                        xlsx_bytes,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )
            assert res.status_code == 201
            xlsx_id = res.json()["id"]
            detail = await client.get(f"/api/v1/uploads/{xlsx_id}", headers=headers_a)
            assert "Widget" in detail.json()["extracted_text"]
            print("PASS: XLSX upload & extraction succeeded")

            # 7. Quick note -> 201
            res = await client.post(
                "/api/v1/uploads/note",
                headers=headers_a,
                json={"title": "Demo Note", "content": "Mention LangGraph and MongoDB Atlas."},
            )
            assert res.status_code == 201
            note_id = res.json()["id"]
            print("PASS: Quick note saved to MongoDB")

            # 8. Cross-user isolation -> 404
            assert (await client.get(f"/api/v1/uploads/{txt_id}", headers=headers_b)).status_code == 404
            assert (await client.delete(f"/api/v1/uploads/{txt_id}", headers=headers_b)).status_code == 404
            assert (
                await client.post(
                    "/api/v1/tasks",
                    headers=headers_b,
                    json={"goal": "Summarize", "file_ids": [txt_id]},
                )
            ).status_code == 404
            print("PASS: Cross-user upload GET, DELETE, and task attachment blocked with 404")

            # 9. Delete own upload -> 200
            assert (await client.delete(f"/api/v1/uploads/{note_id}", headers=headers_a)).status_code == 200
            print("PASS: Owner delete succeeded")

    print("✅ ALL UPLOADS & EXTRACTION TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_uploads_tests())
