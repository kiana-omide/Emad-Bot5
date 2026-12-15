from __future__ import annotations

import asyncio
import logging
import subprocess
import sys

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.bot.dispatcher import create_dispatcher
from app.config.logging import setup_logging
from app.config.settings import get_settings
from app.database.engine import DatabaseManager
from app.database.repositories import AdminRepository, SettingsRepository
from app.services.group_service import GroupService
from app.services.notification_service import NotificationService
from app.services.order_service import OrderService
from app.services.panel_client import PanelClient
from app.services.payment_service import PaymentService
from app.services.subscription_service import SubscriptionService
from app.services.user_service import UserService
from app.web.health import HealthServer

logger = logging.getLogger(__name__)


def run_alembic_migrations() -> None:
    try:
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            check=True,
            capture_output=True,
            text=True,
        )
        logger.info("Alembic database migrations applied successfully.")
    except subprocess.CalledProcessError as exc:
        logger.error("Database migration failed: %s", exc.stderr or exc.stdout or exc)
        raise


async def retry_worker_loop(
    subscription_service: SubscriptionService,
    interval_seconds: int,
    max_retries: int,
    stop_event: asyncio.Event,
) -> None:
    while not stop_event.is_set():
        try:
            recovered = await subscription_service.process_retry_queue(max_retries=max_retries)
            if recovered > 0:
                logger.info("Background recovery worker fulfilled %d pending order(s).", recovered)
        except Exception as exc:
            logger.error("Error in background retry worker: %s", exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=float(interval_seconds))
        except asyncio.TimeoutError:
            continue


async def main() -> None:
    settings = get_settings()
    setup_logging(
        level=settings.log_level,
        extra_secrets=[
            settings.bot_token.get_secret_value(),
            settings.emad_api_key.get_secret_value(),
        ],
    )
    logger.info("Starting %s ...", settings.project_name)

    run_alembic_migrations()

    db = DatabaseManager(settings.database_url)
    await db.init_models()

    async with db.session() as session:
        await AdminRepository(session).sync_env_admins(settings.admin_ids)
        set_repo = SettingsRepository(session)
        if not await set_repo.get("channel_url"):
            await set_repo.set("channel_url", settings.public_channel_url)
        if not await set_repo.get("support_url"):
            await set_repo.set("support_url", settings.support_url)

    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    panel_client = PanelClient(
        base_url=settings.emad_panel_url,
        api_key=settings.emad_api_key.get_secret_value(),
        timeout=settings.panel_timeout_seconds,
    )

    group_service = GroupService(panel_client=panel_client)
    try:
        async with db.session() as session:
            synced = await group_service.sync_groups(session)
            logger.info("Initial EMAD group sync complete (%d groups).", len(synced))
    except Exception as exc:
        logger.warning("Initial EMAD group sync deferred (panel unreachable at startup): %s", exc)

    user_service = UserService(panel_client=panel_client)
    order_service = OrderService()
    payment_service = PaymentService()
    notification_service = NotificationService(bot=bot, admin_ids=settings.admin_ids)
    subscription_service = SubscriptionService(
        db=db,
        user_service=user_service,
        notification_service=notification_service,
    )

    dp = create_dispatcher(
        settings=settings,
        db=db,
        panel_client=panel_client,
        group_service=group_service,
        order_service=order_service,
        payment_service=payment_service,
        subscription_service=subscription_service,
        notification_service=notification_service,
    )

    health_server = HealthServer(db=db, port=settings.port)
    await health_server.start()

    stop_event = asyncio.Event()
    retry_task = asyncio.create_task(
        retry_worker_loop(
            subscription_service=subscription_service,
            interval_seconds=settings.retry_interval_seconds,
            max_retries=settings.max_provision_retries,
            stop_event=stop_event,
        )
    )

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        me = await bot.get_me()
        logger.info("Authenticated Telegram Bot: @%s (id=%s)", me.username, me.id)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        logger.info("Shutting down %s gracefully...", settings.project_name)
        stop_event.set()
        retry_task.cancel()
        await asyncio.gather(retry_task, return_exceptions=True)
        await health_server.stop()
        await panel_client.close()
        await bot.session.close()
        await db.dispose()


if __name__ == "__main__":
    asyncio.run(main())
