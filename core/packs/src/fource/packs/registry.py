"""Reads what an organisation has installed."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs.models import PackVersion
from fource.packs.versions import Version


async def installed_versions(session: AsyncSession) -> list[PackVersion]:
    """Every installed version in the session's organisation, by pack id and then by version."""
    found = await session.scalars(select(PackVersion))
    return sorted(found, key=lambda row: (row.pack_id, Version.parse(row.version)))
