import os
from collections.abc import AsyncIterator
from datetime import datetime
from functools import cache
from typing import Annotated, Any, ClassVar
from uuid import UUID, uuid7

from fastapi import Depends
from sqlalchemy import DateTime, ForeignKey, MetaData, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
    }


UuidPk = Annotated[UUID, mapped_column(primary_key=True, default=uuid7)]
CreatedAt = Annotated[datetime, mapped_column(server_default=func.now())]
UpdatedAt = Annotated[datetime, mapped_column(server_default=func.now(), onupdate=func.now())]
UserFk = Annotated[UUID, mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)]
WorkflowFk = Annotated[UUID, mapped_column(ForeignKey("workflows.id", ondelete="CASCADE"))]


@cache
def session_factory() -> async_sessionmaker[AsyncSession]:
    # Created on first use: the engine only connects when a query runs
    return async_sessionmaker(
        create_async_engine(os.environ["DATABASE_URL"], hide_parameters=True),
        expire_on_commit=False,
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request. Nothing is saved unless the route commits."""
    async with session_factory()() as session:
        yield session


Session = Annotated[AsyncSession, Depends(get_session)]
