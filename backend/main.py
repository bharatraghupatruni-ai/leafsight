import io
import logging
import os
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, Any, List

from fastapi import FastAPI, File, UploadFile, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from PIL import Image, UnidentifiedImageError

from .inference_service import get_inference_service, InferenceService
from .explainability_service import ExplainabilityService
from .auth import admin_router, auth_router, get_cors_origins
from .predictions import predictions_router
from .analytics import admin_analytics_router, analytics_router
from .db import check_db_health, close_db, connect_db, ensure_collections_and_validators, ensure_indexes
from .db.config import MongoConfigError


logger = logging.getLogger("leafsight")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ALLOWED_IMAGE_TYPES = {
    "image/jpeg", "image/jpg", "image/png", "image/webp", "image/bmp"
}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP", "BMP"}

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
UPLOAD_CHUNK_SIZE = 1024 * 1024      # 1 MB
MAX_IMAGE_PIXELS = 40_000_000        # 40 MP guard against decompression bombs

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

ALLOWED_ORIGINS = get_cors_origins()

# Resolved absolute path to the test dataset
# Walks up from this file: backend/ → project root → data/processed/test/
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_DATA_DIR = _PROJECT_ROOT / "data" / "processed" / "test"

# Canonical class names (order is intentional)
KNOWN_CLASSES: List[str] = ["Bacterialblight", "Blast", "Brownspot", "Tungro"]

# Number of sample filenames to expose per class (full image served on demand)
SAMPLES_PER_CLASS = 8


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[LeafSight] FastAPI initializing…")
    try:
        service = get_inference_service()
        print(f"[LeafSight] Backend ready on device: {service.device}")
    except Exception:
        logger.exception("[LeafSight] Error preloading model during startup.")

    try:
        db = await connect_db()
        print(f"[LeafSight] MongoDB connected to database: {db.name}")
        try:
            await ensure_collections_and_validators(db)
            await ensure_indexes(db)
        except Exception:
            logger.warning(
                "[LeafSight] Could not auto-sync MongoDB validators/indexes during startup."
            )
    except MongoConfigError:
        logger.info(
            "[LeafSight] MongoDB is not configured (MONGODB_URI unset); continuing without database."
        )
        print("[LeafSight] MongoDB is not configured; continuing without database.")
    except Exception:
        logger.warning(
            "[LeafSight] MongoDB unavailable during startup; continuing without database."
        )
        print("[LeafSight] MongoDB unavailable during startup; continuing without database.")

    yield
    await close_db()
    print("[LeafSight] Backend shutting down.")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="LEAFSIGHT API",
    description="Intelligent Rice Leaf Disease Recognition Backend",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Authorization"],
)

_PRIVATE_API_PREFIXES = (
    "/api/auth/me",
    "/api/predictions",
    "/api/analytics",
    "/api/admin",
)


@app.middleware("http")
async def add_private_cache_headers(request, call_next):
    """Ensure authenticated user-scoped and admin responses are never cached by browsers or proxies."""
    response = await call_next(request)
    path = request.url.path or ""
    if any(path == prefix or path.startswith(f"{prefix}/") for prefix in _PRIVATE_API_PREFIXES):
        response.headers["Cache-Control"] = "private, no-store, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(predictions_router)
app.include_router(analytics_router)
app.include_router(admin_analytics_router)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def read_upload_limited(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    chunks: List[bytes] = []
    total = 0
    while True:
        chunk = await file.read(UPLOAD_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Uploaded file exceeds the 10 MB size limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def validate_and_open_image(file: UploadFile, contents: bytes) -> Image.Image:
    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Uploaded file exceeds the 10 MB size limit.",
        )

    filename = (file.filename or "").lower()
    ext = Path(filename).suffix
    mime = (file.content_type or "").lower().split(";")[0].strip()

    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported image format. Supported: PNG, JPG, JPEG, WEBP, BMP.",
        )
    if mime and mime != "application/octet-stream" and mime not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported image format. Supported: PNG, JPG, JPEG, WEBP, BMP.",
        )

    try:
        with Image.open(io.BytesIO(contents)) as probe:
            detected_format = (probe.format or "").upper()
            width, height = probe.size
            if width * height > MAX_IMAGE_PIXELS:
                logger.warning("Rejected oversized-dimension image upload: %s (%dx%d)", file.filename, width, height)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Image dimensions exceed the maximum allowed limit.",
                )
            probe.verify()
    except HTTPException:
        raise
    except Image.DecompressionBombError:
        logger.warning("Rejected decompression-bomb image upload: %s", file.filename)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image dimensions exceed the maximum allowed limit.",
        )
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or invalid image file.",
        )

    if detected_format not in ALLOWED_PIL_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported image format. Supported: PNG, JPG, JPEG, WEBP, BMP.",
        )

    try:
        image = Image.open(io.BytesIO(contents))
        image.load()
        return image
    except Image.DecompressionBombError:
        logger.warning("Rejected oversized-dimension image during decode: %s", file.filename)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image dimensions exceed the maximum allowed limit.",
        )
    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or invalid image file.",
        )


def _get_class_dir(class_name: str) -> Path:
    """Resolve and validate a class directory, preventing path traversal."""
    if class_name not in KNOWN_CLASSES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown class '{class_name}'. Valid: {KNOWN_CLASSES}",
        )
    class_dir = TEST_DATA_DIR / class_name
    if not class_dir.is_dir():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Test data directory not found for class '{class_name}'.",
        )
    return class_dir


def _list_image_files(class_dir: Path) -> List[str]:
    """Return sorted list of image filenames in a class directory."""
    return sorted(
        f.name
        for f in class_dir.iterdir()
        if f.is_file() and f.suffix.lower() in ALLOWED_EXTENSIONS
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    return {
        "project": "LEAFSIGHT",
        "title": "Intelligent Rice Leaf Disease Recognition",
        "docs": "/docs",
        "health": "/api/health",
    }


async def _get_database_status() -> str:
    try:
        db_health = await check_db_health()
    except Exception:
        logger.warning("Database health check failed.")
        return "disconnected"
    raw_status = db_health.get("status")
    if raw_status == "ok" and db_health.get("connected") is True:
        return "connected"
    if raw_status == "unconfigured":
        return "unconfigured"
    return "disconnected"


@app.get("/api/health")
async def health_check():
    db_status = await _get_database_status()
    try:
        service = await run_in_threadpool(get_inference_service)
        if service.model is None:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status": "unavailable",
                    "model_loaded": False,
                    "device": str(service.device),
                    "database": db_status,
                },
            )
        return {
            "status": "ok",
            "model_loaded": True,
            "device": str(service.device),
            "database": db_status,
        }
    except Exception:
        logger.exception("Health check failed: model unavailable.")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unavailable",
                "model_loaded": False,
                "device": "unknown",
                "database": db_status,
            },
        )


@app.get("/api/samples")
def list_samples() -> Dict[str, Any]:
    """
    Return a structured list of verified test-set samples.
    Exposes up to SAMPLES_PER_CLASS deterministically-chosen filenames per class.
    Full images are served via GET /api/samples/{class_name}/{filename}.
    """
    if not TEST_DATA_DIR.is_dir():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Test dataset directory not found on server.",
        )

    classes = []
    for cls in KNOWN_CLASSES:
        try:
            class_dir = TEST_DATA_DIR / cls
            if not class_dir.is_dir():
                continue
            all_files = _list_image_files(class_dir)
            total = len(all_files)
            # Pick evenly-spaced samples for a representative spread
            if total <= SAMPLES_PER_CLASS:
                chosen = all_files
            else:
                step = total // SAMPLES_PER_CLASS
                chosen = [all_files[i * step] for i in range(SAMPLES_PER_CLASS)]

            classes.append({
                "name": cls,
                "count": total,
                "samples": chosen,
            })
        except Exception:
            logger.exception("Failed to list samples for class '%s'.", cls)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to list test samples.",
            )

    return {"classes": classes, "samples_per_class": SAMPLES_PER_CLASS}


@app.get("/api/samples/{class_name}/{filename}")
def serve_sample_image(class_name: str, filename: str):
    """
    Serve a single verified test-set image.
    Strictly validates class_name and filename to prevent path traversal.
    """
    class_dir = _get_class_dir(class_name)

    # Sanitize filename: reject anything with path separators or dots that go up
    safe_name = Path(filename).name  # strip any directory component
    if safe_name != filename or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )

    file_path = class_dir / safe_name

    # Ensure the resolved path is still inside the class directory
    try:
        file_path.resolve().relative_to(class_dir.resolve())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename (path traversal attempt).",
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File '{filename}' not found in class '{class_name}'.",
        )

    suffix = file_path.suffix.lower()
    media_type_map = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png", ".webp": "image/webp", ".bmp": "image/bmp",
    }
    media_type = media_type_map.get(suffix, "image/jpeg")

    return FileResponse(path=str(file_path), media_type=media_type)


@app.post("/api/predict")
async def predict(file: UploadFile = File(...)) -> Dict[str, Any]:
    try:
        contents = await read_upload_limited(file)
        image = await run_in_threadpool(validate_and_open_image, file, contents)
        service = await run_in_threadpool(get_inference_service)
        if service.model is None:
            raise RuntimeError("Model is not initialized.")
        return await run_in_threadpool(service.predict, image)
    except HTTPException:
        raise
    except (FileNotFoundError, RuntimeError):
        logger.exception("Prediction failed: model unavailable.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model is currently unavailable.",
        )
    except Exception:
        logger.exception("Unexpected error during prediction.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Inference failed due to an internal server error.",
        )


@app.post("/api/explain")
async def explain(file: UploadFile = File(...)) -> Dict[str, Any]:
    try:
        contents = await read_upload_limited(file)
        image = await run_in_threadpool(validate_and_open_image, file, contents)
        service = await run_in_threadpool(get_inference_service)
        if service.model is None:
            raise RuntimeError("Model is not initialized.")
        return await run_in_threadpool(ExplainabilityService.explain, image)
    except HTTPException:
        raise
    except (FileNotFoundError, RuntimeError):
        logger.exception("Explainability failed: model unavailable.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model is currently unavailable.",
        )
    except Exception:
        logger.exception("Unexpected error during explainability.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Explainability failed due to an internal server error.",
        )
