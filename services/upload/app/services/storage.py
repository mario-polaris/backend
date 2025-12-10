"""MinIO / S3-compatible object storage client."""

import io
import logging
from urllib.parse import urlparse

from miniio import Minio

from services.upload.app.config import settings

logger = logging.getLogger(__name__)

_client: Minio | None = None


def get_storage_client() -> Minio:
    global _client
    if _client is None:
        _client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
    return _client


def upload_file(storage_key: str, data: bytes, content_type: str) -> str:
    client = get_storage_client()
    client.put_object(
        settings.minio_bucket,
        storage_key,
        io.BytesIO(data),
        length=len(data),
        content_type=content_type,
    )
    logger.info("Uploaded %s to %s", storage_key, settings.minio_bucket)
    return storage_key


def generate_presigned_url(storage_key: str, expires_seconds: int = 3600) -> str:
    from datetime import timedelta
    client = get_storage_client()
    url = client.presigned_put_object(
        settings.minio_bucket,
        storage_key,
        expires=timedelta(seconds=expires_seconds),
    )
    return url


def get_download_url(storage_key: str, expires_seconds: int = 3600) -> str:
    from datetime import timedelta
    client = get_storage_client()
    url = client.presigned_get_object(
        settings.minio_bucket,
        storage_key,
        expires=timedelta(seconds=expires_seconds),
    )
    return url


def delete_file(storage_key: str):
    client = get_storage_client()
    client.remove_object(settings.minio_bucket, storage_key)
    logger.info("Deleted %s from %s", storage_key, settings.minio_bucket)
