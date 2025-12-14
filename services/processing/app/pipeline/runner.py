"""Pipeline runner — orchestrates processing steps for a file."""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from services.processing.app.models.job import ProcessingJob, ProcessingStep
from services.processing.app.pipeline.steps import extract_metadata, generate_thumbnail, convert_format

logger = logging.getLogger(__name__)

# Ordered list of pipeline steps
PIPELINE_STEPS = [
    ("metadata_extraction", extract_metadata),
    ("thumbnail_generation", generate_thumbnail),
    ("format_conversion", convert_format),
]


async def create_job(session: AsyncSession, file_id: str, user_id: str) -> ProcessingJob:
    job = ProcessingJob(
        file_id=uuid.UUID(file_id),
        user_id=uuid.UUID(user_id),
        status="pending",
    )
    session.add(job)
    await session.flush()

    for order, (name, _) in enumerate(PIPELINE_STEPS):
        step = ProcessingStep(
            job_id=job.id,
            name=name,
            order=order,
            status="pending",
        )
        session.add(step)

    await session.commit()
    await session.refresh(job)
    return job


async def run_pipeline(
    session: AsyncSession,
    job: ProcessingJob,
    storage_key: str,
    content_type: str,
) -> ProcessingJob:
    """Run all processing steps sequentially."""
    job.status = "processing"
    job.started_at = datetime.now(timezone.utc)
    await session.commit()

    all_results = {}
    failed = False

    for step in sorted(job.steps, key=lambda s: s.order):
        step.status = "processing"
        step.started_at = datetime.now(timezone.utc)
        await session.commit()

        # Find the matching step function
        step_func = None
        for name, func in PIPELINE_STEPS:
            if name == step.name:
                step_func = func
                break

        if not step_func:
            step.status = "failed"
            step.error_message = f"Unknown step: {step.name}"
            step.completed_at = datetime.now(timezone.utc)
            await session.commit()
            failed = True
            break

        # Run the step (sync, runs in thread if needed)
        result = step_func(storage_key, content_type)

        step.completed_at = datetime.now(timezone.utc)
        step.result = result.data

        if result.success:
            step.status = "completed"
            all_results[step.name] = result.data
        else:
            step.status = "failed"
            step.error_message = result.error
            failed = True
            await session.commit()
            break

        await session.commit()

    # Update job status
    job.completed_at = datetime.now(timezone.utc)
    job.results = all_results

    if failed:
        job.status = "failed"
        job.error_message = "One or more pipeline steps failed"
    else:
        job.status = "completed"

    await session.commit()
    await session.refresh(job)
    return job
