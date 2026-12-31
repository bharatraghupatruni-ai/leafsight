"""MongoDB GridFS storage wrapper for original uploaded rice leaf images."""

from __future__ import annotations

import io
import logging
import uuid
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from gridfs.errors import NoFile

from backend.db.client import get_gridfs_bucket
from backend.db.schemas import GRIDFS_BUCKET_NAME

logger = logging.getLogger("leafsight.predictions.storage")

_MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
}


class GridFSImageStorage:
    """
    Stores and retrieves original prediction images in MongoDB GridFS.
    Always uses server-generated identifiers; never trusts client-supplied paths.
    """

    def __init__(self, bucket: Any | None = None, bucket_name: str = GRIDFS_BUCKET_NAME) -> None:
        self._bucket = bucket
        self.bucket_name = bucket_name

    @property
    def bucket(self):
        return self._bucket if self._bucket is not None else get_gridfs_bucket(self.bucket_name)

    @staticmethod
    def build_safe_storage_name(content_type: str) -> str:
        ext = _MIME_TO_EXT.get(content_type.lower().split(";")[0].strip(), ".bin")
        return f"leaf-{uuid.uuid4().hex}{ext}"

    async def upload_image(
        self,
        *,
        data: bytes,
        content_type: str,
        user_id: str,
        prediction_id: str,
        image_role: str = "original",
    ) -> tuple[ObjectId | str, str]:
        """Upload raw image bytes to GridFS and return (file_id, generated_storage_name)."""
        storage_name = self.build_safe_storage_name(content_type)
        file_id = await self.bucket.upload_from_stream(
            storage_name,
            io.BytesIO(data),
            metadata={
                "user_id": str(user_id),
                "prediction_id": str(prediction_id),
                "image_role": image_role,
                "content_type": content_type,
            },
        )
        return file_id, storage_name

    async def download_image(
        self,
        file_id: str | ObjectId,
        *,
        expected_user_id: str | None = None,
    ) -> bytes:
        """Read stored image bytes from GridFS by ID, optionally verifying metadata ownership."""
        oid: ObjectId | str = file_id
        if not isinstance(file_id, ObjectId):
            try:
                oid = ObjectId(str(file_id))
            except (InvalidId, TypeError):
                oid = str(file_id)
        stream = await self.bucket.open_download_stream(oid)
        if expected_user_id is not None:
            meta = getattr(stream, "metadata", None) or {}
            owner = meta.get("user_id")
            if owner is not None and str(owner) != str(expected_user_id):
                raise PermissionError("GridFS object owner does not match requesting user.")
        return await stream.read()

    async def delete_image(self, file_id: str | ObjectId) -> bool:
        """Delete a GridFS file idempotently. Returns True if deleted or already absent."""
        oid: ObjectId | str = file_id
        if not isinstance(file_id, ObjectId):
            try:
                oid = ObjectId(str(file_id))
            except (InvalidId, TypeError):
                oid = str(file_id)
        try:
            await self.bucket.delete(oid)
            return True
        except NoFile:
            logger.info("GridFS file '%s' already absent during cleanup.", oid)
            return True
        except Exception as exc:
            logger.error("GridFS delete failed for '%s' (%s).", oid, type(exc).__name__)
            return False
