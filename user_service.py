from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from app.services.panel_client import (
    PanelAPIError,
    PanelClient,
    PanelUserCreateRequest,
    PanelUserResponse,
)

logger = logging.getLogger(__name__)


@dataclass
class ProvisionedAccount:
    panel_username: str
    panel_user_id: int | None
    subscription_url: str
    traffic_limit_bytes: int
    expires_at: datetime | None
    status: str


class UserService:
    def __init__(self, panel_client: PanelClient) -> None:
        self.panel = panel_client

    async def provision_vpn_account(
        self,
        username: str,
        traffic_gb: int,
        duration_days: int,
        group_ids: list[int],
        order_reference: str,
        telegram_user_id: int,
    ) -> ProvisionedAccount:
        if not group_ids:
            raise PanelAPIError("No valid EMAD group IDs assigned to this subscription plan.")

        existing_user: PanelUserResponse | None = await self.panel.get_user(username)
        if existing_user is not None:
            sub_url = self.panel.resolve_subscription_url(existing_user)
            expires_dt = self.panel.parse_expire_datetime(existing_user.expire)
            existing_limit = (
                existing_user.data_limit
                if existing_user.data_limit is not None
                else self.panel.gb_to_bytes(traffic_gb)
            )
            return ProvisionedAccount(
                panel_username=existing_user.username,
                panel_user_id=existing_user.id,
                subscription_url=sub_url,
                traffic_limit_bytes=existing_limit,
                expires_at=expires_dt,
                status=existing_user.status,
            )

        data_limit_bytes = self.panel.gb_to_bytes(traffic_gb)
        expire_iso, expires_dt = self.panel.days_to_iso_expire(duration_days)

        req = PanelUserCreateRequest(
            username=username,
            data_limit=data_limit_bytes,
            expire=expire_iso,
            group_ids=group_ids,
            status="active",
            note=f"VIVA StoreBot | Order: {order_reference} | TG: {telegram_user_id}",
        )
        created = await self.panel.create_user(req)
        sub_url = self.panel.resolve_subscription_url(created)
        logger.info(
            "Provisioned EMAD user '%s' for order %s (groups=%s)",
            created.username,
            order_reference,
            group_ids,
        )
        return ProvisionedAccount(
            panel_username=created.username,
            panel_user_id=created.id,
            subscription_url=sub_url,
            traffic_limit_bytes=data_limit_bytes,
            expires_at=expires_dt,
            status=created.status,
        )
