"""
AgentReady FastAPI Dependency Injection
Provides async DB session and settings access.
"""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, settings
from app.database import async_session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an AsyncSession per request and close it after."""
    async with async_session_factory() as session:
        yield session


def get_settings() -> Settings:
    return settings


DBSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
