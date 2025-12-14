"""Processing pipeline step implementations."""

import io
import logging
from dataclasses import dataclass

from minio import Minio
from PIL import Image

from services.processing.app.config import settings

logger = logging.getLogger(__name__)


def get_minio_client() -> Minio:
    return Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=settings.minio_secure,
    )


@dataclass
class StepResult:
    success: bool
    data: dict
    error: str | None = None


def extract_metadata(storage_key: str, content_type: str) -> StepResult:
    """Extract file metadata (dimensions for images, size, etc)."""
    try:
        client = get_minio_client()
        stat = client.stat_object(settings.minio_bucket, storage_key)

        metadata = {
            "content_type": stat.content_type,
            "size_bytes": stat.size,
            "etag": stat.etag,
            "last_modified": stat.last_modified.isoformat() if stat.last_modified else None,
        }

        if content_type.startswith("image/"):
            response = client.get_object(settings.minio_bucket, storage_key)
            img_data = response.read()
            response.close()
            response.release_conn()

            img = Image.open(io.BytesIO(img_data))
            metadata["width"] = img.width
            metadata["height"] = img.height
            metadata["format"] = img.format
            metadata["mode"] = img.mode

        return StepResult(success=True, data=metadata)

    except Exception as e:
        logger.error("Metadata extraction failed for %s: %s", storage_key, e)
        return StepResult(success=False, data={}, error=str(e))


def generate_thumbnail(storage_key: str, content_type: str) -> StepResult:
    """Generate a thumbnail for image files."""
    if not content_type.startswith("image/"):
        return StepResult(success=True, data={"skipped": True, "reason": "not an image"})

    try:
        client = get_minio_client()
        response = client.get_object(settings.minio_bucket, storage_key)
        img_data = response.read()
        response.close()
        response.release_conn()

        img = Image.open(io.BytesIO(img_data))

        # Convert to RGB if necessary (e.g. RGBA PNGs)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        img.thumbnail((256, 256))

        thumb_buffer = io.BytesIO()
        img.save(thumb_buffer, format="JPEG", quality=85)
        thumb_buffer.seek(0)
        thumb_size = thumb_buffer.getbuffer().nbytes

        thumb_key = f"thumbnails/{storage_key.rsplit('/', 1)[-1]}_thumb.jpg"

        client.put_object(
            settings.minio_thumbnails_bucket,
            thumb_key,
            thumb_buffer,
            length=thumb_size,
            content_type="image/jpeg",
        )

        return StepResult(
            success=True,
            data={
                "thumbnail_key": thumb_key,
                "thumbnail_bucket": settings.minio_thumbnails_bucket,
                "thumbnail_size": thumb_size,
                "thumbnail_dimensions": f"{img.width}x{img.height}",
            },
        )

    except Exception as e:
        logger.error("Thumbnail generation failed for %s: %s", storage_key, e)
        return StepResult(success=False, data={}, error=str(e))


def convert_format(storage_key: str, content_type: str) -> StepResult:
    """Convert image to WebP for optimized storage."""
    if not content_type.startswith("image/"):
        return StepResult(success=True, data={"skipped": True, "reason": "not an image"})

    if content_type == "image/webp":
        return StepResult(success=True, data={"skipped": True, "reason": "already webp"})

    try:
        client = get_minio_client()
        response = client.get_object(settings.minio_bucket, storage_key)
        img_data = response.read()
        response.close()
        response.release_conn()

        img = Image.open(io.BytesIO(img_data))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        webp_buffer = io.BytesIO()
        img.save(webp_buffer, format="WebP", quality=85)
        webp_buffer.seek(0)
        webp_size = webp_buffer.getbuffer().nbytes

        webp_key = f"converted/{storage_key.rsplit('/', 1)[-1]}.webp"

        client.put_object(
            settings.minio_bucket,
            webp_key,
            webp_buffer,
            length=webp_size,
            content_type="image/webp",
        )

        original_size = len(img_data)
        savings = round((1 - webp_size / original_size) * 100, 1) if original_size > 0 else 0

        return StepResult(
            success=True,
            data={
                "webp_key": webp_key,
                "webp_size": webp_size,
                "original_size": original_size,
                "savings_percent": savings,
            },
        )

    except Exception as e:
        logger.error("Format conversion failed for %s: %s", storage_key, e)
        return StepResult(success=False, data={}, error=str(e))
