"""
Explicit, secure CLI bootstrap script for creating or promoting an admin account.

Reads ADMIN_EMAIL, ADMIN_FULL_NAME, and ADMIN_PASSWORD from environment variables
or prompts interactively via getpass. Never hardcodes credentials.

Usage:
    python -m backend.scripts.create_admin
"""

from __future__ import annotations

import asyncio
import getpass
import os
import sys

from backend.auth.security import (
    hash_password,
    validate_email_address,
    validate_password_policy,
)
from backend.db import (
    COLLECTION_ADMIN_ACTIVITY,
    COLLECTION_USERS,
    close_db,
    connect_db,
    initialize_database_foundation,
    utc_now,
)


async def _bootstrap_admin() -> int:
    email_raw = os.getenv("ADMIN_EMAIL") or input("Admin email: ")
    full_name = (os.getenv("ADMIN_FULL_NAME") or input("Admin full name: ")).strip()
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")

    try:
        email = validate_email_address(email_raw)
        validate_password_policy(password, email=email)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if len(full_name) < 2:
        print("Error: Full name must be at least 2 characters.", file=sys.stderr)
        return 1

    db = await connect_db()
    try:
        await initialize_database_foundation(db)
        users = db[COLLECTION_USERS]
        now = utc_now()
        existing = await users.find_one({"email": email})
        if existing is not None:
            await users.update_one(
                {"_id": existing["_id"]},
                {
                    "$set": {
                        "role": "admin",
                        "is_active": True,
                        "email_verified": True,
                        "email_verified_at": existing.get("email_verified_at") or now,
                        "updated_at": now,
                    }
                },
            )
            admin_id = existing["_id"]
            action = "admin.bootstrap.promoted"
            print(f"Promoted existing account '{email}' to admin.")
        else:
            doc = {
                "email": email,
                "full_name": full_name,
                "avatar_url": None,
                "role": "admin",
                "store_images": False,
                "is_active": True,
                "password_hash": hash_password(password),
                "email_verified": True,
                "email_verified_at": now,
                "password_updated_at": now,
                "created_at": now,
                "updated_at": now,
            }
            res = await users.insert_one(doc)
            admin_id = res.inserted_id
            action = "admin.bootstrap.created"
            print(f"Created verified admin account '{email}'.")

        await db[COLLECTION_ADMIN_ACTIVITY].insert_one(
            {
                "admin_id": admin_id,
                "action": action,
                "target_type": "user",
                "target_id": str(admin_id),
                "metadata": {"source": "cli_bootstrap"},
                "created_at": now,
            }
        )
        return 0
    finally:
        await close_db()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_bootstrap_admin()))
