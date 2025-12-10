"""Upload service business logic."""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from services.upload.app.models.file import File
from services.upload.app.services.storage import upload_file, get_download_url, delete_file

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp", "application/pdf",
}


def validate_file(filename: str, content_type: str, size: int, max_size_mb: int):
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError(f"Unsupported file type: {content_type}")
    if size > max_size_mb * 1024 * 1024:
        raise ValueError(f"File too large (max {max_size_mb}MB)")
    if not filename or len(filename) > 500:
        raise ValueError("Invalid filename")


async def create_file_record(
    session: AsyncSession,
    user_id: str,
    filename: str,
    content_type: str,
    size_bytes: int,
    data: bytes,
) -> File:
    storage_key = f"{user_id}/{uuid.uuid4()}/{filename}"

    # Upload to object storage (sync call, run in threadpool in real prod)
    upload_file(storage_key, data, content_type)

    file_record = File(
        user_id=uuid.UUID(user_id),
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        storage_key=storage_key,
        status="uploaded",
    )
    session.add(file_record)
    await session.commit()
    await session.refresh(file_record)
    return file_record


async def get_file(session: AsyncSession, file_id: uuid.UUID, user_id: str) -> File | None:
    result = await session.execute(
        select(File).where(File.id == file_id).where(File.user_id == uuid.UUID(user_id))
    )
    return result.scalar_one_or_none()


async def list_files(
    session: AsyncSession,
    user_id: str,
    page: int = 1,
    page_size: int = 20,
    status_filter: str | None = None,
) -> tuple[list[File], int]:
    query = select(File).where(File.user_id == uuid.UUID(user_id))
    count_query = select(func.count()).select_from(File).where(File.user_id == uuid.UUID(user_id))

    if status_filter:
        query = query.where(File.status == status_filter)
        count_query = count_query.where(File.status == status_filter)

    query = query.order_by(File.created_at.desc()).offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    files = list(result.scalars().all())

    count_result = await session.execute(count_query)
    total = count_result.scalar()

    return files, total


async def delete_file_record(session: AsyncSession, file_id: uuid.UUID, user_id: str) -> bool:
    file_record = await get_file(session, file_id, user_id)
    if not file_record:
        return False

    try:
        delete_file(file_record.storage_key)
    except Exception as e:
        logger.error("Failed to delete from storage: %s", e)

    await session.delete(file_record)
    await session.commit()
    return True
