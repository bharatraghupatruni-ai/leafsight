"""Idempotent MongoDB Atlas collection validator, index, and disease seed setup."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import CollectionInvalid, OperationFailure

from .client import close_db, connect_db, utc_now
from .schemas import (
    ALL_COLLECTIONS,
    COLLECTION_DISEASES,
    COLLECTION_INDEXES,
    COLLECTION_VALIDATORS,
)

logger = logging.getLogger("leafsight.db.seed")

# Seeded strictly from existing frontend/src/config.js DISEASE_INFO.
# Fields unavailable in DISEASE_INFO (prevention) are intentionally left empty.
DISEASE_SEED_DATA: tuple[dict[str, str], ...] = (
    {
        "code": "Bacterialblight",
        "slug": "bacterial-blight",
        "display_name": "Bacterial Blight",
        "pathogen": "Xanthomonas oryzae pv. oryzae",
        "severity": "High",
        "symptoms": (
            "Water-soaked streaks on leaf blades that enlarge and turn "
            "yellowish-white with wavy margins."
        ),
        "management": (
            "Use resistant cultivars, balanced nitrogen fertilization, "
            "and ensure field drainage."
        ),
        "prevention": "",
        "color_hex": "#e11d48",
    },
    {
        "code": "Blast",
        "slug": "rice-blast",
        "display_name": "Rice Blast",
        "pathogen": "Magnaporthe oryzae (Pyricularia oryzae)",
        "severity": "Critical",
        "symptoms": (
            "Spindle-shaped or diamond-shaped lesions with grayish centers "
            "and dark brown borders on leaves."
        ),
        "management": (
            "Apply recommended fungicides (e.g. Tricyclazole), avoid excess "
            "nitrogen, maintain continuous flood."
        ),
        "prevention": "",
        "color_hex": "#ea580c",
    },
    {
        "code": "Brownspot",
        "slug": "brown-spot",
        "display_name": "Brown Spot",
        "pathogen": "Bipolaris oryzae (Cochliobolus miyabeanus)",
        "severity": "Moderate",
        "symptoms": (
            "Circular to oval brown lesions with yellow halos distributed "
            "across the leaf blade."
        ),
        "management": (
            "Improve soil fertility (potassium & micronutrients), treat seeds "
            "before sowing, manage water levels."
        ),
        "prevention": "",
        "color_hex": "#d97706",
    },
    {
        "code": "Tungro",
        "slug": "tungro",
        "display_name": "Rice Tungro Disease",
        "pathogen": (
            "Rice tungro bacilliform virus & spherical virus "
            "(vectored by Green Leafhopper)"
        ),
        "severity": "Severe",
        "symptoms": (
            "Stunted growth, reduced tillering, and yellow-orange "
            "discoloration starting from leaf tips."
        ),
        "management": (
            "Control green leafhopper vectors, practice synchronous planting, "
            "rogue infected stubble."
        ),
        "prevention": "",
        "color_hex": "#9333ea",
    },
)


def _is_unauthorized_collmod(exc: OperationFailure) -> bool:
    """True when a least-privilege DB user lacks collMod permission (e.g. Atlas readWrite)."""
    msg = str(exc).lower()
    return exc.code == 13 or "not allowed to do action [collmod]" in msg


async def _apply_validator_if_permitted(
    db: AsyncDatabase,
    name: str,
    validator: dict[str, Any],
) -> None:
    try:
        await db.command(
            {
                "collMod": name,
                "validator": validator,
                "validationLevel": "strict",
                "validationAction": "error",
            }
        )
    except OperationFailure as exc:
        if _is_unauthorized_collmod(exc):
            logger.warning(
                "Skipping collMod validator update on '%s': database user lacks collMod privilege.",
                name,
            )
            return
        raise


async def ensure_collections_and_validators(db: AsyncDatabase) -> list[str]:
    """Create missing collections with strict JSON Schema validators or update existing ones."""
    existing = set(await db.list_collection_names())
    configured: list[str] = []

    for name in ALL_COLLECTIONS:
        validator = COLLECTION_VALIDATORS[name]
        if name not in existing:
            try:
                await db.create_collection(
                    name,
                    validator=validator,
                    validationLevel="strict",
                    validationAction="error",
                )
            except CollectionInvalid:
                await _apply_validator_if_permitted(db, name, validator)
        else:
            await _apply_validator_if_permitted(db, name, validator)
        configured.append(name)

    return configured


async def ensure_indexes(db: AsyncDatabase) -> dict[str, list[str]]:
    """Create all declared MongoDB indexes idempotently."""
    created: dict[str, list[str]] = {}
    for name, index_models in COLLECTION_INDEXES.items():
        if index_models:
            created[name] = await db[name].create_indexes(index_models)
    return created


async def seed_diseases(db: AsyncDatabase) -> int:
    """Idempotently upsert the four canonical LEAFSIGHT diseases using UTC timestamps."""
    collection = db[COLLECTION_DISEASES]
    now = utc_now()
    upserted_or_updated = 0

    for item in DISEASE_SEED_DATA:
        doc = {**item, "updated_at": now}
        await collection.update_one(
            {"code": item["code"]},
            {"$set": doc},
            upsert=True,
        )
        upserted_or_updated += 1

    return upserted_or_updated


async def initialize_database_foundation(db: AsyncDatabase) -> dict[str, Any]:
    """Run validators, indexes, and disease seeding in order."""
    collections = await ensure_collections_and_validators(db)
    indexes = await ensure_indexes(db)
    seeded = await seed_diseases(db)
    return {
        "database": db.name,
        "collections": collections,
        "indexes": indexes,
        "diseases_seeded": seeded,
    }


async def _main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    db = await connect_db()
    try:
        summary = await initialize_database_foundation(db)
        print(f"Database foundation initialized: {summary}")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(_main())
