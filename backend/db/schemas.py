"""Collection names, JSON Schema validators, and index definitions for MongoDB Atlas."""

from __future__ import annotations

from pymongo import ASCENDING, DESCENDING, IndexModel

COLLECTION_USERS = "users"
COLLECTION_DISEASES = "diseases"
COLLECTION_PREDICTIONS = "predictions"
COLLECTION_PREDICTION_IMAGES = "prediction_images"
COLLECTION_ADMIN_ACTIVITY = "admin_activity"
COLLECTION_REFRESH_SESSIONS = "refresh_sessions"
COLLECTION_AUTH_TOKENS = "auth_tokens"

ALL_COLLECTIONS = (
    COLLECTION_USERS,
    COLLECTION_DISEASES,
    COLLECTION_PREDICTIONS,
    COLLECTION_PREDICTION_IMAGES,
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_REFRESH_SESSIONS,
    COLLECTION_AUTH_TOKENS,
)

# Canonical class ordering matching model/class_names.json and backend/inference_service.py
DISEASE_CODES = ("Bacterialblight", "Blast", "Brownspot", "Tungro")
ALLOWED_USER_ROLES = ("user", "admin")
ALLOWED_SOURCE_TYPES = ("upload", "sample")
ALLOWED_IMAGE_ROLES = ("original", "heatmap_overlay", "heatmap_pure")
ALLOWED_AUTH_TOKEN_PURPOSES = ("email_verification", "password_reset")
ALLOWED_IMAGE_STORAGE_STATUSES = ("not_retained", "stored", "failed", "pending")
GRIDFS_BUCKET_NAME = "prediction_images_fs"

# Lowercase, trimmed email pattern (normalized before storage and checked by validator)
_NORMALIZED_EMAIL_PATTERN = r"^[^@\sA-Z]+@[^@\sA-Z]+\.[^@\sA-Z]+$"
_HEX_COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
_SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"

COLLECTION_VALIDATORS: dict[str, dict] = {
    COLLECTION_USERS: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "email",
                "full_name",
                "avatar_url",
                "role",
                "store_images",
                "is_active",
                "created_at",
                "updated_at",
            ],
            "properties": {
                "_id": {},
                "email": {
                    "bsonType": "string",
                    "pattern": _NORMALIZED_EMAIL_PATTERN,
                    "description": "Normalized lowercase unique email address.",
                },
                "full_name": {
                    "bsonType": ["string", "null"],
                },
                "avatar_url": {
                    "bsonType": ["string", "null"],
                },
                "role": {
                    "enum": list(ALLOWED_USER_ROLES),
                    "description": "Role must be 'user' or 'admin'.",
                },
                "store_images": {
                    "bsonType": "bool",
                },
                "is_active": {
                    "bsonType": "bool",
                },
                "password_hash": {
                    "bsonType": ["string", "null"],
                    "description": "Argon2id password hash; never plaintext.",
                },
                "email_verified": {
                    "bsonType": "bool",
                    "description": "Whether email ownership has been verified.",
                },
                "email_verified_at": {
                    "bsonType": ["date", "null"],
                },
                "password_updated_at": {
                    "bsonType": ["date", "null"],
                },
                "created_at": {
                    "bsonType": "date",
                },
                "updated_at": {
                    "bsonType": "date",
                },
            },
        }
    },
    COLLECTION_DISEASES: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "code",
                "slug",
                "display_name",
                "pathogen",
                "severity",
                "symptoms",
                "management",
                "prevention",
                "color_hex",
                "updated_at",
            ],
            "properties": {
                "_id": {},
                "code": {
                    "enum": list(DISEASE_CODES),
                    "description": "Must match one of the four LEAFSIGHT model classes.",
                },
                "slug": {
                    "bsonType": "string",
                    "pattern": _SLUG_PATTERN,
                },
                "display_name": {"bsonType": "string", "minLength": 1},
                "pathogen": {"bsonType": "string"},
                "severity": {"bsonType": "string"},
                "symptoms": {"bsonType": "string"},
                "management": {"bsonType": "string"},
                "prevention": {"bsonType": "string"},
                "color_hex": {
                    "bsonType": "string",
                    "pattern": _HEX_COLOR_PATTERN,
                },
                "updated_at": {"bsonType": "date"},
            },
        }
    },
    COLLECTION_PREDICTIONS: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "user_id",
                "predicted_class",
                "confidence",
                "probabilities",
                "source_type",
                "model_version",
                "created_at",
            ],
            "properties": {
                "_id": {},
                "user_id": {"bsonType": ["objectId", "string"]},
                "predicted_class": {"enum": list(DISEASE_CODES)},
                "confidence": {
                    "bsonType": ["double", "decimal", "int", "long"],
                    "minimum": 0,
                    "maximum": 1,
                },
                "probabilities": {
                    "bsonType": "object",
                    "required": list(DISEASE_CODES),
                    "properties": {
                        code: {
                            "bsonType": ["double", "decimal", "int", "long"],
                            "minimum": 0,
                            "maximum": 1,
                        }
                        for code in DISEASE_CODES
                    },
                },
                "image_width": {"bsonType": ["int", "long", "null"], "minimum": 1},
                "image_height": {"bsonType": ["int", "long", "null"], "minimum": 1},
                "source_type": {"enum": list(ALLOWED_SOURCE_TYPES)},
                "original_filename": {"bsonType": ["string", "null"]},
                "model_version": {"bsonType": "string", "minLength": 1},
                "inference_device": {"bsonType": ["string", "null"]},
                "latency_ms": {"bsonType": ["int", "long", "double", "null"], "minimum": 0},
                "user_notes": {"bsonType": ["string", "null"]},
                "image_stored": {"bsonType": "bool"},
                "image_storage_status": {"enum": list(ALLOWED_IMAGE_STORAGE_STATUSES)},
                "image_id": {"bsonType": ["objectId", "string", "null"]},
                "idempotency_key": {"bsonType": ["string", "null"], "maxLength": 128},
                "explainability_available": {"bsonType": "bool"},
                "description": {"bsonType": ["string", "null"]},
                "created_at": {"bsonType": "date"},
            },
        }
    },
    COLLECTION_PREDICTION_IMAGES: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "prediction_id",
                "user_id",
                "storage_provider",
                "bucket_name",
                "storage_path",
                "image_role",
                "content_type",
                "size_bytes",
                "created_at",
            ],
            "properties": {
                "_id": {},
                "prediction_id": {"bsonType": ["objectId", "string"]},
                "user_id": {"bsonType": ["objectId", "string"]},
                "storage_provider": {"bsonType": "string", "minLength": 1},
                "bucket_name": {"bsonType": "string", "minLength": 1},
                "storage_path": {"bsonType": "string", "minLength": 1},
                "image_role": {"enum": list(ALLOWED_IMAGE_ROLES)},
                "content_type": {"bsonType": "string", "minLength": 1},
                "size_bytes": {"bsonType": ["int", "long"], "minimum": 0},
                "created_at": {"bsonType": "date"},
            },
        }
    },
    # Audit records are treated as immutable: append-only, no update/delete helpers exposed.
    COLLECTION_ADMIN_ACTIVITY: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["admin_id", "action", "created_at"],
            "properties": {
                "_id": {},
                "admin_id": {"bsonType": ["objectId", "string"]},
                "action": {"bsonType": "string", "minLength": 1},
                "target_type": {"bsonType": ["string", "null"]},
                "target_id": {"bsonType": ["string", "null"]},
                "metadata": {"bsonType": "object"},
                "created_at": {"bsonType": "date"},
            },
        }
    },
    # Hashed refresh-token sessions supporting rotation, family revocation, and reuse detection.
    COLLECTION_REFRESH_SESSIONS: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "user_id",
                "family_id",
                "token_hash",
                "expires_at",
                "created_at",
                "revoked_at",
            ],
            "properties": {
                "_id": {},
                "user_id": {"bsonType": ["objectId", "string"]},
                "family_id": {"bsonType": "string", "minLength": 1},
                "token_hash": {"bsonType": "string", "minLength": 32},
                "expires_at": {"bsonType": "date"},
                "created_at": {"bsonType": "date"},
                "revoked_at": {"bsonType": ["date", "null"]},
                "replaced_by_hash": {"bsonType": ["string", "null"]},
                "user_agent": {"bsonType": ["string", "null"]},
                "ip_address": {"bsonType": ["string", "null"]},
            },
        }
    },
    # Single-use hashed verification and password-reset tokens.
    COLLECTION_AUTH_TOKENS: {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "user_id",
                "purpose",
                "token_hash",
                "expires_at",
                "used_at",
                "created_at",
            ],
            "properties": {
                "_id": {},
                "user_id": {"bsonType": ["objectId", "string"]},
                "purpose": {"enum": list(ALLOWED_AUTH_TOKEN_PURPOSES)},
                "token_hash": {"bsonType": "string", "minLength": 32},
                "expires_at": {"bsonType": "date"},
                "used_at": {"bsonType": ["date", "null"]},
                "created_at": {"bsonType": "date"},
            },
        }
    },
}

COLLECTION_INDEXES: dict[str, list[IndexModel]] = {
    COLLECTION_USERS: [
        IndexModel([("email", ASCENDING)], unique=True, name="uq_users_email"),
        IndexModel([("created_at", DESCENDING)], name="ix_users_created_at"),
    ],
    COLLECTION_DISEASES: [
        IndexModel([("code", ASCENDING)], unique=True, name="uq_diseases_code"),
        IndexModel([("slug", ASCENDING)], unique=True, name="uq_diseases_slug"),
    ],
    COLLECTION_PREDICTIONS: [
        IndexModel(
            [("user_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_predictions_user_created",
        ),
        IndexModel(
            [("user_id", ASCENDING), ("predicted_class", ASCENDING), ("created_at", DESCENDING)],
            name="ix_predictions_user_class_created",
        ),
        IndexModel(
            [("user_id", ASCENDING), ("idempotency_key", ASCENDING)],
            unique=True,
            partialFilterExpression={"idempotency_key": {"$type": "string"}},
            name="uq_predictions_user_idempotency",
        ),
        IndexModel(
            [("created_at", DESCENDING)],
            name="ix_predictions_created_at",
        ),
    ],
    COLLECTION_PREDICTION_IMAGES: [
        IndexModel([("prediction_id", ASCENDING)], name="ix_prediction_images_prediction"),
        IndexModel([("user_id", ASCENDING)], name="ix_prediction_images_user"),
    ],
    COLLECTION_ADMIN_ACTIVITY: [
        IndexModel(
            [("admin_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_admin_activity_admin_created",
        ),
    ],
    COLLECTION_REFRESH_SESSIONS: [
        IndexModel([("token_hash", ASCENDING)], unique=True, name="uq_refresh_sessions_token_hash"),
        IndexModel(
            [("user_id", ASCENDING), ("family_id", ASCENDING)],
            name="ix_refresh_sessions_user_family",
        ),
        IndexModel(
            [("expires_at", ASCENDING)],
            expireAfterSeconds=0,
            name="ix_refresh_sessions_expires_at",
        ),
    ],
    COLLECTION_AUTH_TOKENS: [
        IndexModel([("token_hash", ASCENDING)], unique=True, name="uq_auth_tokens_token_hash"),
        IndexModel(
            [("user_id", ASCENDING), ("purpose", ASCENDING)],
            name="ix_auth_tokens_user_purpose",
        ),
        IndexModel(
            [("expires_at", ASCENDING)],
            expireAfterSeconds=0,
            name="ix_auth_tokens_expires_at",
        ),
    ],
}
