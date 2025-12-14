"""Processing service REST API — exposes job status."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from services.processing.app.api.dependencies import get_session, get_user_id
from services.processing.app.models.job import ProcessingJob
from services.processing.app.schemas.job import JobResponse, JobListResponse

router = APIRouter(prefix="/jobs", tags=["processing"])


@router.get("/", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    query = (
        select(ProcessingJob)
        .options(selectinload(ProcessingJob.steps))
        .where(ProcessingJob.user_id == uuid.UUID(user_id))
    )
    count_query = (
        select(func.count())
        .select_from(ProcessingJob)
        .where(ProcessingJob.user_id == uuid.UUID(user_id))
    )

    if status_filter:
        query = query.where(ProcessingJob.status == status_filter)
        count_query = count_query.where(ProcessingJob.status == status_filter)

    query = query.order_by(ProcessingJob.created_at.desc()).offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    jobs = list(result.scalars().all())

    count_result = await session.execute(count_query)
    total = count_result.scalar()

    return JobListResponse(jobs=jobs, total=total, page=page, page_size=page_size)


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: uuid.UUID,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(ProcessingJob)
        .options(selectinload(ProcessingJob.steps))
        .where(ProcessingJob.id == job_id)
        .where(ProcessingJob.user_id == uuid.UUID(user_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.get("/file/{file_id}", response_model=list[JobResponse])
async def get_jobs_by_file(
    file_id: uuid.UUID,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(ProcessingJob)
        .options(selectinload(ProcessingJob.steps))
        .where(ProcessingJob.file_id == file_id)
        .where(ProcessingJob.user_id == uuid.UUID(user_id))
        .order_by(ProcessingJob.created_at.desc())
    )
    return list(result.scalars().all())
