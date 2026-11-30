"""Repository for managing user accounts and credentials in MongoDB."""
from datetime import datetime, timezone
import logging
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserRepository:
    """Data access repository for the 'users' collection."""

    def __init__(self, db: Any):
        self._db = db
        self._collection = db["users"]

    async def ensure_indexes(self) -> None:
        """Enforces unique index on normalized_email for data integrity."""
        try:
            await self._collection.create_index(
                "normalized_email",
                unique=True,
                name="idx_users_normalized_email_unique",
            )
        except Exception as exc:
            logger.warning("Failed to create index on users.normalized_email: %s", exc)

    async def create(
        self,
        email: str,
        normalized_email: str,
        password_hash: str,
        is_email_verified: bool = False,
    ) -> dict[str, Any]:
        """
        Inserts a new user record.
        Raises ValueError if an account with this normalized_email already exists.
        """
        now = _utc_now()
        doc = {
            "email": email.strip(),
            "normalized_email": normalized_email.strip().lower(),
            "password_hash": password_hash,
            "is_email_verified": is_email_verified,
            "created_at": now,
            "updated_at": now,
            "last_login_at": None,
        }
        try:
            res = await self._collection.insert_one(doc)
            doc["_id"] = str(res.inserted_id)
            return doc
        except DuplicateKeyError as exc:
            raise ValueError(f"An account with the email address '{email}' already exists.") from exc

    async def get_by_id(self, user_id: str) -> Optional[dict[str, Any]]:
        """Retrieves a user document by hex ObjectId."""
        try:
            obj_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return None

        doc = await self._collection.find_one({"_id": obj_id})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def get_by_normalized_email(self, normalized_email: str) -> Optional[dict[str, Any]]:
        """Retrieves a user document by normalized email address."""
        if not normalized_email:
            return None
        doc = await self._collection.find_one({"normalized_email": normalized_email.strip().lower()})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc

    async def mark_email_verified(self, user_id: str) -> bool:
        """Marks the user's email as verified."""
        try:
            obj_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return False

        now = _utc_now()
        res = await self._collection.update_one(
            {"_id": obj_id},
            {
                "$set": {
                    "is_email_verified": True,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0

    async def update_password_hash(self, user_id: str, new_password_hash: str) -> bool:
        """Updates the stored Argon2id password hash."""
        try:
            obj_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return False

        now = _utc_now()
        res = await self._collection.update_one(
            {"_id": obj_id},
            {
                "$set": {
                    "password_hash": new_password_hash,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0

    async def update_last_login(self, user_id: str) -> bool:
        """Updates last_login_at timestamp upon successful authentication."""
        try:
            obj_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            return False

        now = _utc_now()
        res = await self._collection.update_one(
            {"_id": obj_id},
            {
                "$set": {
                    "last_login_at": now,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0
