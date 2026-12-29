"""Environment-based configuration for MongoDB Atlas."""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

try:
    from dotenv import load_dotenv

    load_dotenv(override=False)
except ImportError:
    # python-dotenv is optional if env vars are supplied by the runtime host.
    pass

DEFAULT_DB_NAME = "leafsight"
DEFAULT_TIMEOUT_MS = 5000


class MongoConfigError(RuntimeError):
    """Raised when required MongoDB configuration is missing or invalid."""


@dataclass(frozen=True)
class MongoConfig:
    uri: str
    db_name: str = DEFAULT_DB_NAME
    server_selection_timeout_ms: int = DEFAULT_TIMEOUT_MS
    connect_timeout_ms: int = DEFAULT_TIMEOUT_MS


def redact_mongo_uri(uri: str | None) -> str:
    """Return a safe representation of a MongoDB URI with credentials and query stripped."""
    if not uri:
        return "<unset>"
    try:
        parsed = urlsplit(uri)
        scheme = parsed.scheme or "mongodb"
        host = parsed.hostname or "<redacted-host>"
        port = f":{parsed.port}" if parsed.port else ""
        return f"{scheme}://<redacted>@{host}{port}"
    except Exception:
        return "<redacted-uri>"


def get_mongo_config(
    *,
    uri: str | None = None,
    db_name: str | None = None,
    server_selection_timeout_ms: int = DEFAULT_TIMEOUT_MS,
    connect_timeout_ms: int = DEFAULT_TIMEOUT_MS,
) -> MongoConfig:
    """Build MongoConfig strictly from environment variables (or explicit arguments)."""
    resolved_uri = (uri if uri is not None else os.getenv("MONGODB_URI", "")).strip()
    if not resolved_uri:
        raise MongoConfigError(
            "MONGODB_URI is not configured. Set it in your environment or .env file."
        )
    if not (
        resolved_uri.startswith("mongodb://")
        or resolved_uri.startswith("mongodb+srv://")
    ):
        raise MongoConfigError(
            "MONGODB_URI must start with 'mongodb://' or 'mongodb+srv://'."
        )

    resolved_db = (
        db_name if db_name is not None else os.getenv("LEAFSIGHT_DB_NAME", DEFAULT_DB_NAME)
    ).strip()
    if not resolved_db:
        raise MongoConfigError(
            "LEAFSIGHT_DB_NAME must not be empty."
        )

    return MongoConfig(
        uri=resolved_uri,
        db_name=resolved_db,
        server_selection_timeout_ms=server_selection_timeout_ms,
        connect_timeout_ms=connect_timeout_ms,
    )
