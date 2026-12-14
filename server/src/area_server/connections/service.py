from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from area_server.connections.models import Connection


async def connected_services(db: AsyncSession, user_id: UUID) -> set[str]:
    """Ids of the services the user connected, e.g. `{"github"}`."""
    return set(await db.scalars(select(Connection.service).where(Connection.user_id == user_id)))
