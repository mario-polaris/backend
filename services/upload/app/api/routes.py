"""Upload service REST API routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from services.upload.app.api.dependencies import get_session, get_user_id
from services.upload.app.config import settings
from services.upload.app.schemas.file import FileResponse, FileListResponse
from services.upload.app.services import upload_service
from services.upload.app.services.storage import get_download_url

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/", response_model=FileResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    data = await file.read()
    content_type = file.content_type or "application/octet-stream"

    try:
        upload_service.validate_file(
            file.filename, content_type, len(data), settings.max_upload_size_mb,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    file_record = await upload_service.create_file_record(
        session, user_id, file.filename, content_type, len(data), data,
    )

    # Publish event for processing and billing
    from services.upload.app.services.event_publisher import publish_file_uploaded
    await publish_file_uploaded(file_record, user_id)

    return file_record


@router.get("/", response_model=FileListResponse)
async def list_files(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    files, total = await upload_service.list_files(session, user_id, page, page_size, status_filter)
    return FileListResponse(files=files, total=total, page=page, page_size=page_size)


@router.get("/{file_id}", response_model=FileResponse)
async def get_file(
    file_id: uuid.UUID,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    file_record = await upload_service.get_file(session, file_id, user_id)
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return file_record


@router.get("/{file_id}/download")
async def download_file(
    file_id: uuid.UUID,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    file_record = await upload_service.get_file(session, file_id, user_id)
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    url = get_download_url(file_record.storage_key)
    return {"download_url": url, "expires_in": 3600}


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: uuid.UUID,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    deleted = await upload_service.delete_file_record(session, file_id, user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
