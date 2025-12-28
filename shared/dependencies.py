"""Shared FastAPI dependencies used across downstream services."""

from fastapi import Request, HTTPException, status


async def get_user_id(request: Request) -> str:
    """Extract user ID from headers forwarded by the API gateway."""
    user_id = request.headers.get("x-user-id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing user context",
        )
    return user_id
