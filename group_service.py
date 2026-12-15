from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.repositories import SettingsRepository
from app.services.panel_client import PanelClient, PanelGroup

ENABLED_GROUPS_KEY = "enabled_panel_group_ids"
CACHED_GROUPS_KEY = "cached_panel_groups"


class GroupService:
    def __init__(self, panel_client: PanelClient) -> None:
        self.panel = panel_client

    async def sync_groups(self, session: AsyncSession) -> list[PanelGroup]:
        groups = await self.panel.list_groups()
        settings_repo = SettingsRepository(session)
        serialized = [{"id": g.id, "name": g.name} for g in groups]
        await settings_repo.set_json(CACHED_GROUPS_KEY, serialized)

        existing_enabled = await settings_repo.get_json(ENABLED_GROUPS_KEY, default=None)
        if existing_enabled is None and groups:
            await settings_repo.set_json(ENABLED_GROUPS_KEY, [g.id for g in groups])
        else:
            valid_ids = {g.id for g in groups}
            if isinstance(existing_enabled, list):
                pruned = [gid for gid in existing_enabled if gid in valid_ids]
                await settings_repo.set_json(ENABLED_GROUPS_KEY, pruned)
        return groups

    async def get_cached_groups(self, session: AsyncSession) -> list[PanelGroup]:
        settings_repo = SettingsRepository(session)
        cached = await settings_repo.get_json(CACHED_GROUPS_KEY, default=[])
        if not cached:
            return await self.sync_groups(session)
        return [PanelGroup(id=int(item["id"]), name=str(item["name"])) for item in cached]

    async def get_enabled_group_ids(self, session: AsyncSession) -> list[int]:
        settings_repo = SettingsRepository(session)
        ids = await settings_repo.get_json(ENABLED_GROUPS_KEY, default=[])
        return [int(x) for x in ids] if isinstance(ids, list) else []

    async def toggle_group(self, session: AsyncSession, group_id: int) -> list[int]:
        enabled = await self.get_enabled_group_ids(session)
        if group_id in enabled:
            enabled.remove(group_id)
        else:
            enabled.append(group_id)
        settings_repo = SettingsRepository(session)
        await settings_repo.set_json(ENABLED_GROUPS_KEY, sorted(enabled))
        return enabled
