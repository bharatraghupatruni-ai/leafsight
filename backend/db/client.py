"""Application-managed async MongoDB Atlas client and collection access."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from .config import MongoConfig, MongoConfigError, get_mongo_config, redact_mongo_uri
from .schemas import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_AUTH_TOKENS,
    COLLECTION_DISEASES,
    COLLECTION_PREDICTION_IMAGES,
    COLLECTION_PREDICTIONS,
    COLLECTION_REFRESH_SESSIONS,
    COLLECTION_USERS,
    GRIDFS_BUCKET_NAME,
)

logger = logging.getLogger("leafsight.db")

_client: AsyncMongoClient | None = None
_db: AsyncDatabase | None = None
_active_config: MongoConfig | None = None

_ALLOWED_PROFILE_UPDATE_FIELDS = frozenset({"full_name", "avatar_url", "store_images"})


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently before indexing or lookup."""
    if not isinstance(email, str):
        raise ValueError("Email must be a string.")
    normalized = email.strip().lower()
    if not normalized or "@" not in normalized or " " in normalized:
        raise ValueError("Invalid email address.")
    return normalized


def build_user_document(
    *,
    email: str,
    full_name: str | None = None,
    avatar_url: str | None = None,
    store_images: bool = False,
    is_active: bool = True,
    password_hash: str | None = None,
    email_verified: bool = False,
) -> dict[str, Any]:
    """
    Build a user document with safe defaults for ordinary registration.
    Always assigns role='user' to prevent self-assigned admin escalation.
    """
    now = utc_now()
    return {
        "email": normalize_email(email),
        "full_name": full_name.strip() if isinstance(full_name, str) else None,
        "avatar_url": avatar_url.strip() if isinstance(avatar_url, str) else None,
        "role": "user",
        "store_images": bool(store_images),
        "is_active": bool(is_active),
        "password_hash": password_hash,
        "email_verified": bool(email_verified),
        "email_verified_at": now if email_verified else None,
        "password_updated_at": now if password_hash else None,
        "created_at": now,
        "updated_at": now,
    }


def sanitize_user_profile_update(updates: dict[str, Any]) -> dict[str, Any]:
    """
    Filter ordinary profile updates to allowed fields only.
    Blocks role, is_active, email, _id, and created_at mutations.
    """
    sanitized = {
        key: value
        for key, value in updates.items()
        if key in _ALLOWED_PROFILE_UPDATE_FIELDS
    }
    if "store_images" in sanitized:
        sanitized["store_images"] = bool(sanitized["store_images"])
    if sanitized:
        sanitized["updated_at"] = utc_now()
    return sanitized


async def connect_db(config: MongoConfig | None = None) -> AsyncDatabase:
    """
    Initialize the single shared AsyncMongoClient and verify connectivity via ping.
    Reuses the existing client if already connected.
    """
    global _client, _db, _active_config

    if _client is not None and _db is not None:
        return _db

    cfg = config if config is not None else get_mongo_config()
    safe_target = redact_mongo_uri(cfg.uri)

    client = AsyncMongoClient(
        cfg.uri,
        serverSelectionTimeoutMS=cfg.server_selection_timeout_ms,
        connectTimeoutMS=cfg.connect_timeout_ms,
        tz_aware=True,
    )
    try:
        await client.admin.command("ping")
    except PyMongoError as exc:
        await client.close()
        logger.error("MongoDB connection failed for target %s (%s).", safe_target, type(exc).__name__)
        raise RuntimeError(
            f"Unable to connect to MongoDB ({safe_target}): {type(exc).__name__}."
        ) from None

    _client = client
    _active_config = cfg
    _db = client[cfg.db_name]
    logger.info("MongoDB connected to database '%s'.", cfg.db_name)
    return _db


def get_client() -> AsyncMongoClient:
    """Return the active application-managed AsyncMongoClient."""
    if _client is None:
        raise RuntimeError("MongoDB client is not initialized. Call connect_db() first.")
    return _client


def get_db() -> AsyncDatabase:
    """Return the active database instance."""
    if _db is None:
        raise RuntimeError("MongoDB database is not initialized. Call connect_db() first.")
    return _db


def get_collection(name: str) -> AsyncCollection:
    """Return a named collection from the active database."""
    return get_db()[name]


def get_users_collection() -> AsyncCollection:
    return get_collection(COLLECTION_USERS)


def get_diseases_collection() -> AsyncCollection:
    return get_collection(COLLECTION_DISEASES)


def get_predictions_collection() -> AsyncCollection:
    return get_collection(COLLECTION_PREDICTIONS)


def get_prediction_images_collection() -> AsyncCollection:
    return get_collection(COLLECTION_PREDICTION_IMAGES)


def get_admin_activity_collection() -> AsyncCollection:
    return get_collection(COLLECTION_ADMIN_ACTIVITY)


def get_refresh_sessions_collection() -> AsyncCollection:
    return get_collection(COLLECTION_REFRESH_SESSIONS)


def get_auth_tokens_collection() -> AsyncCollection:
    return get_collection(COLLECTION_AUTH_TOKENS)


def get_gridfs_bucket(bucket_name: str = GRIDFS_BUCKET_NAME):
    """Return an AsyncGridFSBucket bound to the active application MongoDB database."""
    from gridfs.asynchronous.grid_file import AsyncGridFSBucket

    return AsyncGridFSBucket(get_db(), bucket_name=bucket_name)


async def check_db_health() -> dict[str, Any]:
    """Check MongoDB connectivity without exposing URIs or credentials."""
    if _client is None or _db is None:
        try:
            get_mongo_config()
        except MongoConfigError:
            return {
                "status": "unconfigured",
                "connected": False,
                "database": None,
            }
        return {
            "status": "unavailable",
            "connected": False,
            "database": None,
        }

    db_name = _active_config.db_name if _active_config is not None else _db.name
    try:
        await _client.admin.command("ping")
        return {
            "status": "ok",
            "connected": True,
            "database": db_name,
        }
    except PyMongoError as exc:
        logger.warning("MongoDB health check failed (%s).", type(exc).__name__)
        return {
            "status": "unavailable",
            "connected": False,
            "database": db_name,
        }


async def close_db() -> None:
    """Gracefully close the application-managed MongoDB client."""
    global _client, _db, _active_config
    if _client is not None:
        await _client.close()
        logger.info("MongoDB connection closed.")
    _client = None
    _db = None
    _active_config = None
