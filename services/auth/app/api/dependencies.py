"""FastAPI dependencies for auth service."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from services.auth.app.config import settings
from services.auth.app.models.user import User
from services.auth.app.services.auth_service import decode_access_token, get_user_by_id
from shared.database import create_db_engine, create_session_factory

engine = create_db_engine(settings.database_url)
session_factory = create_session_factory(engine)

security = HTTPBearer()


async def get_session():
    async with session_factory() as session:
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_session),
) -> User:
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    user = await get_user_by_id(session, payload["sub"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user
