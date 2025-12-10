"""FastAPI dependencies for upload service."""

from fastapi import Request, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from services.upload.app.config import settings
from shared.database import create_db_engine, create_session_factory

engine = create_db_engine(settings.database_url)
session_factory = create_session_factory(engine)


async def get_session():
    async with session_factory() as session:
        yield session


async def get_user_id(request: Request) -> str:
    """Extract user ID from forwarded headers (set by gateway)."""
    user_id = request.headers.get("x-user-id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing user context",
        )
    return user_id
