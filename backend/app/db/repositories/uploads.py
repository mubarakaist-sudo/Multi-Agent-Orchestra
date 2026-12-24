"""Repository for persisted user uploads (files and notes) in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId

logger = logging.getLogger(__name__)


def _serialize_upload(doc: dict[str, Any], include_text: bool = True) -> dict[str, Any]:
    out = {
        "_id": str(doc["_id"]),
        "user_id": doc.get("user_id"),
        "filename": doc.get("filename", "untitled"),
        "content_type": doc.get("content_type", "application/octet-stream"),
        "source_type": doc.get("source_type", "file"),
        "size_bytes": int(doc.get("size_bytes", 0)),
        "char_count": int(doc.get("char_count", 0)),
        "truncated": bool(doc.get("truncated", False)),
        "created_at": doc.get("created_at", datetime.now(timezone.utc)),
    }
    if include_text:
        out["extracted_text"] = doc.get("extracted_text", "")
    return out


class UploadRepository:
    """Data access layer for the `uploads` collection."""

    def __init__(self, db):
        self.collection = db["uploads"]

    async def ensure_indexes(self) -> None:
        try:
            await self.collection.create_index([("user_id", 1), ("created_at", -1)])
        except Exception as exc:
            logger.warning("Failed to create index on uploads: %s", exc)

    async def create(
        self,
        user_id: str,
        filename: str,
        content_type: str,
        size_bytes: int,
        source_type: str,
        extracted_text: str,
        truncated: bool = False,
        data_base64: Optional[str] = None,
    ) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "user_id": user_id,
            "filename": filename,
            "content_type": content_type,
            "source_type": source_type,
            "size_bytes": size_bytes,
            "char_count": len(extracted_text),
            "truncated": truncated,
            "extracted_text": extracted_text,
            "created_at": datetime.now(timezone.utc),
        }
        if data_base64 is not None:
            doc["data_base64"] = data_base64
        result = await self.collection.insert_one(doc)
        doc["_id"] = result.inserted_id
        return _serialize_upload(doc, include_text=True)

    async def get_by_id(self, upload_id: str) -> Optional[dict[str, Any]]:
        try:
            oid = ObjectId(upload_id)
        except (InvalidId, TypeError):
            return None
        doc = await self.collection.find_one({"_id": oid})
        return _serialize_upload(doc, include_text=True) if doc else None

    async def get_many_for_user(self, file_ids: list[str], user_id: str) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for fid in file_ids:
            doc = await self.get_by_id(fid)
            if doc and doc.get("user_id") == user_id:
                results.append(doc)
        return results

    async def list_for_user(self, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort("created_at", -1).limit(limit)
        docs = await cursor.to_list(length=limit)
        return [_serialize_upload(d, include_text=False) for d in docs]

    async def delete_for_user(self, upload_id: str, user_id: str) -> bool:
        try:
            oid = ObjectId(upload_id)
        except (InvalidId, TypeError):
            return False
        doc = await self.collection.find_one({"_id": oid})
        if not doc or doc.get("user_id") != user_id:
            return False
        res = await self.collection.delete_one({"_id": oid})
        return getattr(res, "deleted_count", 0) > 0
