"""Async MongoDB repository for users, refresh sessions, auth tokens, and admin activity."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from backend.db.client import (
    build_user_document,
    get_db,
    normalize_email,
    sanitize_user_profile_update,
    utc_now,
)
from backend.db.schemas import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_AUTH_TOKENS,
    COLLECTION_REFRESH_SESSIONS,
    COLLECTION_USERS,
)


def _to_object_id(raw_id: str | ObjectId) -> ObjectId | str:
    if isinstance(raw_id, ObjectId):
        return raw_id
    try:
        return ObjectId(str(raw_id))
    except (InvalidId, TypeError):
        return str(raw_id)


def serialize_public_user(doc: dict[str, Any]) -> dict[str, Any]:
    """Strip password hashes and internal fields before returning user data."""
    return {
        "id": str(doc["_id"]),
        "email": doc["email"],
        "full_name": doc.get("full_name"),
        "avatar_url": doc.get("avatar_url"),
        "role": doc.get("role", "user"),
        "store_images": bool(doc.get("store_images", False)),
        "is_active": bool(doc.get("is_active", True)),
        "email_verified": bool(doc.get("email_verified", False)),
        "email_verified_at": doc.get("email_verified_at"),
        "created_at": doc["created_at"],
        "updated_at": doc["updated_at"],
    }


def serialize_admin_activity(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "admin_id": str(doc["admin_id"]),
        "action": doc["action"],
        "target_type": doc.get("target_type"),
        "target_id": doc.get("target_id"),
        "metadata": doc.get("metadata") or {},
        "created_at": doc["created_at"],
    }


class AuthRepository:
    """Data-access layer over the shared application MongoDB database."""

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        self._db = db

    @property
    def db(self) -> AsyncDatabase:
        return self._db if self._db is not None else get_db()

    @property
    def users(self):
        return self.db[COLLECTION_USERS]

    @property
    def refresh_sessions(self):
        return self.db[COLLECTION_REFRESH_SESSIONS]

    @property
    def auth_tokens(self):
        return self.db[COLLECTION_AUTH_TOKENS]

    @property
    def admin_activity(self):
        return self.db[COLLECTION_ADMIN_ACTIVITY]

    # --- Users ---

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.users.find_one({"email": normalize_email(email)})

    async def find_user_by_id(self, user_id: str | ObjectId) -> dict[str, Any] | None:
        oid = _to_object_id(user_id)
        doc = await self.users.find_one({"_id": oid})
        if doc is None and isinstance(oid, ObjectId):
            doc = await self.users.find_one({"_id": str(user_id)})
        return doc

    async def create_user(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        email_verified: bool = False,
    ) -> dict[str, Any] | None:
        """Insert a standard 'user' account. Returns None if email already exists."""
        doc = build_user_document(
            email=email,
            full_name=full_name,
            password_hash=password_hash,
            email_verified=email_verified,
        )
        try:
            res = await self.users.insert_one(doc)
        except DuplicateKeyError:
            return None
        doc["_id"] = res.inserted_id
        return doc

    async def mark_email_verified(self, user_id: str | ObjectId, now: datetime | None = None) -> dict[str, Any] | None:
        ts = now or utc_now()
        oid = _to_object_id(user_id)
        return await self.users.find_one_and_update(
            {"_id": oid},
            {
                "$set": {
                    "email_verified": True,
                    "email_verified_at": ts,
                    "updated_at": ts,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def update_user_password(
        self,
        user_id: str | ObjectId,
        password_hash: str,
        now: datetime | None = None,
    ) -> dict[str, Any] | None:
        ts = now or utc_now()
        oid = _to_object_id(user_id)
        return await self.users.find_one_and_update(
            {"_id": oid},
            {
                "$set": {
                    "password_hash": password_hash,
                    "password_updated_at": ts,
                    "updated_at": ts,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def update_user_profile(
        self,
        user_id: str | ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        sanitized = sanitize_user_profile_update(updates)
        if not sanitized:
            return await self.find_user_by_id(user_id)
        oid = _to_object_id(user_id)
        return await self.users.find_one_and_update(
            {"_id": oid},
            {"$set": sanitized},
            return_document=ReturnDocument.AFTER,
        )

    async def list_users(self, *, skip: int = 0, limit: int = 100) -> list[dict[str, Any]]:
        cursor = self.users.find({}).sort("created_at", DESCENDING).skip(skip).limit(limit)
        return await cursor.to_list(length=limit)

    async def update_user_status(self, user_id: str | ObjectId, is_active: bool) -> dict[str, Any] | None:
        oid = _to_object_id(user_id)
        return await self.users.find_one_and_update(
            {"_id": oid},
            {"$set": {"is_active": bool(is_active), "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )

    async def update_user_role(self, user_id: str | ObjectId, role: str) -> dict[str, Any] | None:
        if role not in {"user", "admin"}:
            raise ValueError("Invalid role.")
        oid = _to_object_id(user_id)
        return await self.users.find_one_and_update(
            {"_id": oid},
            {"$set": {"role": role, "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )

    # --- Single-use Auth Tokens (email verification / password reset) ---

    async def invalidate_unused_tokens(self, user_id: str | ObjectId, purpose: str, now: datetime | None = None) -> int:
        ts = now or utc_now()
        oid = _to_object_id(user_id)
        res = await self.auth_tokens.update_many(
            {"user_id": oid, "purpose": purpose, "used_at": None},
            {"$set": {"used_at": ts}},
        )
        return int(res.modified_count)

    async def store_auth_token(
        self,
        *,
        user_id: str | ObjectId,
        purpose: str,
        token_hash: str,
        expires_at: datetime,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        doc = {
            "user_id": _to_object_id(user_id),
            "purpose": purpose,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "used_at": None,
            "created_at": now or utc_now(),
        }
        res = await self.auth_tokens.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def consume_auth_token(
        self,
        *,
        token_hash: str,
        purpose: str,
        now: datetime | None = None,
    ) -> dict[str, Any] | None:
        """Atomically mark a valid, unexpired, unused token as consumed and return it."""
        ts = now or utc_now()
        return await self.auth_tokens.find_one_and_update(
            {
                "token_hash": token_hash,
                "purpose": purpose,
                "used_at": None,
                "expires_at": {"$gt": ts},
            },
            {"$set": {"used_at": ts}},
            return_document=ReturnDocument.AFTER,
        )

    # --- Refresh Token Sessions ---

    async def create_refresh_session(
        self,
        *,
        user_id: str | ObjectId,
        family_id: str,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None = None,
        ip_address: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        doc = {
            "user_id": _to_object_id(user_id),
            "family_id": family_id,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "created_at": now or utc_now(),
            "revoked_at": None,
            "replaced_by_hash": None,
            "user_agent": (user_agent or "")[:256] or None,
            "ip_address": (ip_address or "")[:64] or None,
        }
        res = await self.refresh_sessions.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def find_refresh_session(self, token_hash: str) -> dict[str, Any] | None:
        return await self.refresh_sessions.find_one({"token_hash": token_hash})

    async def rotate_refresh_session_atomic(
        self,
        *,
        old_token_hash: str,
        new_token_hash: str,
        now: datetime | None = None,
    ) -> dict[str, Any] | None:
        """Atomically revoke an active, unexpired refresh session and record its replacement."""
        ts = now or utc_now()
        return await self.refresh_sessions.find_one_and_update(
            {
                "token_hash": old_token_hash,
                "revoked_at": None,
                "expires_at": {"$gt": ts},
            },
            {
                "$set": {
                    "revoked_at": ts,
                    "replaced_by_hash": new_token_hash,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def revoke_session_by_hash(self, token_hash: str, now: datetime | None = None) -> int:
        ts = now or utc_now()
        res = await self.refresh_sessions.update_one(
            {"token_hash": token_hash, "revoked_at": None},
            {"$set": {"revoked_at": ts}},
        )
        return int(res.modified_count)

    async def revoke_session_family(self, family_id: str, now: datetime | None = None) -> int:
        ts = now or utc_now()
        res = await self.refresh_sessions.update_many(
            {"family_id": family_id, "revoked_at": None},
            {"$set": {"revoked_at": ts}},
        )
        return int(res.modified_count)

    async def revoke_all_user_sessions(
        self,
        user_id: str | ObjectId,
        *,
        exclude_family_id: str | None = None,
        now: datetime | None = None,
    ) -> int:
        ts = now or utc_now()
        query: dict[str, Any] = {"user_id": _to_object_id(user_id), "revoked_at": None}
        if exclude_family_id:
            query["family_id"] = {"$ne": exclude_family_id}
        res = await self.refresh_sessions.update_many(query, {"$set": {"revoked_at": ts}})
        return int(res.modified_count)

    # --- Immutable Admin Activity ---

    async def append_admin_activity(
        self,
        *,
        admin_id: str | ObjectId,
        action: str,
        target_type: str | None = None,
        target_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        doc = {
            "admin_id": _to_object_id(admin_id),
            "action": action,
            "target_type": target_type,
            "target_id": str(target_id) if target_id is not None else None,
            "metadata": metadata or {},
            "created_at": utc_now(),
        }
        res = await self.admin_activity.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def list_admin_activity(self, *, limit: int = 100) -> list[dict[str, Any]]:
        cursor = self.admin_activity.find({}).sort("created_at", DESCENDING).limit(limit)
        return await cursor.to_list(length=limit)
