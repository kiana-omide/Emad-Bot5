from __future__ import annotations

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.handlers import (
    admin,
    customers,
    payments,
    plans,
    start,
    subscriptions,
    support,
)
from app.bot.middlewares.admin_guard import AdminGuardMiddleware, RateLimitMiddleware
from app.config.settings import Settings
from app.database.engine import DatabaseManager
from app.services.group_service import GroupService
from app.services.notification_service import NotificationService
from app.services.order_service import OrderService
from app.services.panel_client import PanelClient
from app.services.payment_service import PaymentService
from app.services.subscription_service import SubscriptionService
from app.utils.validators import InMemoryRateLimiter


def create_dispatcher(
    settings: Settings,
    db: DatabaseManager,
    panel_client: PanelClient,
    group_service: GroupService,
    order_service: OrderService,
    payment_service: PaymentService,
    subscription_service: SubscriptionService,
    notification_service: NotificationService,
) -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())

    dp["settings"] = settings
    dp["db"] = db
    dp["panel_client"] = panel_client
    dp["group_service"] = group_service
    dp["order_service"] = order_service
    dp["payment_service"] = payment_service
    dp["subscription_service"] = subscription_service
    dp["notification_service"] = notification_service

    admin_guard = AdminGuardMiddleware(admin_ids=settings.admin_ids)
    rate_limiter = RateLimitMiddleware(
        rate_limiter=InMemoryRateLimiter(max_events=15, window_seconds=10.0),
        admin_ids=settings.admin_ids,
    )

    dp.message.outer_middleware(admin_guard)
    dp.callback_query.outer_middleware(admin_guard)
    dp.message.outer_middleware(rate_limiter)
    dp.callback_query.outer_middleware(rate_limiter)

    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(plans.router)
    dp.include_router(customers.router)
    dp.include_router(subscriptions.router)
    dp.include_router(payments.router)
    dp.include_router(support.router)

    return dp
