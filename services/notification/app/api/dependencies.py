"""FastAPI dependencies for notification service."""

from services.notification.app.config import settings
from shared.database import create_db_engine, create_session_factory
from shared.dependencies import get_user_id  # noqa: F401

engine = create_db_engine(settings.database_url)
session_factory = create_session_factory(engine)


async def get_session():
    async with session_factory() as session:
        yield session
