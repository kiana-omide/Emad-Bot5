from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.database.engine import DatabaseManager
from app.database.models import OrderStatus, Subscription, utc_now
from app.database.repositories import OrderRepository, SubscriptionRepository
from app.services.user_service import UserService
from app.utils.usernames import generate_panel_username

if TYPE_CHECKING:
    from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class SubscriptionService:
    def __init__(
        self,
        db: DatabaseManager,
        user_service: UserService,
        notification_service: NotificationService | None = None,
    ) -> None:
        self.db = db
        self.user_service = user_service
        self.notifications = notification_service

    async def fulfill_paid_order(self, order_id: int, notify_customer: bool = True) -> Subscription | None:
        async with self.db.session() as session:
            order_repo = OrderRepository(session)
            order = await order_repo.get_by_id(order_id, for_update=True)
            if not order:
                logger.error("Order ID %s not found during fulfillment.", order_id)
                return None

            if order.status == OrderStatus.DELIVERED.value and order.subscription is not None:
                return order.subscription

            if order.status not in {
                OrderStatus.PAYMENT_CONFIRMED.value,
                OrderStatus.DELIVERY_FAILED.value,
                OrderStatus.PROCESSING.value,
            }:
                return None

            order.status = OrderStatus.PROCESSING.value
            snapshot = order.plan_snapshot or {}
            panel_username = snapshot.get("reserved_panel_username")
            if not panel_username:
                panel_username = generate_panel_username(
                    order.telegram_user_id, order.public_order_id
                )
                snapshot = {**snapshot, "reserved_panel_username": panel_username}
                order.plan_snapshot = snapshot

            traffic_gb = int(snapshot.get("traffic_gb", 0))
            duration_days = int(snapshot.get("duration_days", 0))
            group_ids = [int(g) for g in snapshot.get("panel_group_ids", [])]
            public_order_id = order.public_order_id
            tg_user_id = order.telegram_user_id

        try:
            account = await self.user_service.provision_vpn_account(
                username=panel_username,
                traffic_gb=traffic_gb,
                duration_days=duration_days,
                group_ids=group_ids,
                order_reference=public_order_id,
                telegram_user_id=tg_user_id,
            )
        except Exception as exc:
            err_msg = str(exc)
            logger.error("Provisioning failed for order %s: %s", public_order_id, err_msg)
            async with self.db.session() as session:
                order_repo = OrderRepository(session)
                failed_order = await order_repo.get_by_id(order_id, for_update=True)
                if failed_order and failed_order.status != OrderStatus.DELIVERED.value:
                    failed_order.status = OrderStatus.DELIVERY_FAILED.value
                    failed_order.retry_count += 1
                    failed_order.last_error = err_msg[:1000]
            if self.notifications:
                await self.notifications.notify_admins_delivery_failure(
                    public_order_id=public_order_id,
                    telegram_user_id=tg_user_id,
                    error_text=err_msg,
                )
            return None

        async with self.db.session() as session:
            order_repo = OrderRepository(session)
            sub_repo = SubscriptionRepository(session)
            done_order = await order_repo.get_by_id(order_id, for_update=True)
            if not done_order:
                return None

            if done_order.subscription is not None:
                done_order.status = OrderStatus.DELIVERED.value
                done_order.delivered_at = done_order.delivered_at or utc_now()
                return done_order.subscription

            sub = await sub_repo.create(
                order_id=done_order.id,
                telegram_user_id=done_order.telegram_user_id,
                panel_username=account.panel_username,
                panel_user_id=account.panel_user_id,
                subscription_url=account.subscription_url,
                traffic_limit=account.traffic_limit_bytes,
                expires_at=account.expires_at,
                status=account.status,
            )
            done_order.status = OrderStatus.DELIVERED.value
            done_order.delivered_at = utc_now()
            done_order.last_error = None
            plan_name = str((done_order.plan_snapshot or {}).get("name", "اشتراک VIVA"))

        if notify_customer and self.notifications:
            await self.notifications.send_subscription_to_customer(
                telegram_user_id=tg_user_id,
                public_order_id=public_order_id,
                plan_name=plan_name,
                subscription=sub,
            )
        return sub

    async def process_retry_queue(self, max_retries: int = 15) -> int:
        async with self.db.session() as session:
            order_repo = OrderRepository(session)
            pending_orders = await order_repo.list_retryable_orders(max_retries=max_retries)
            order_ids = [o.id for o in pending_orders]

        recovered = 0
        for oid in order_ids:
            sub = await self.fulfill_paid_order(oid, notify_customer=True)
            if sub is not None:
                recovered += 1
        return recovered
