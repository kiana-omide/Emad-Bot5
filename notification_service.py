from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.database.models import Subscription
from app.utils.formatters import escape_html, format_tehran_jalali

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, bot: Bot, admin_ids: list[int]) -> None:
        self.bot = bot
        self.admin_ids = admin_ids

    async def send_subscription_to_customer(
        self,
        telegram_user_id: int,
        public_order_id: str,
        plan_name: str,
        subscription: Subscription,
    ) -> bool:
        traffic_gb = int(subscription.traffic_limit // (1024**3)) if subscription.traffic_limit else 0
        traffic_str = f"{traffic_gb} گیگابایت" if traffic_gb > 0 else "نامحدود"
        expire_str = format_tehran_jalali(subscription.expires_at)

        text = (
            "🎉 <b>اشتراک VIVA VPN شما با موفقیت فعال شد!</b>\n\n"
            f"🧾 <b>شماره سفارش:</b> <code>{escape_html(public_order_id)}</code>\n"
            f"📦 <b>پلن:</b> {escape_html(plan_name)}\n"
            f"👤 <b>نام کاربری سرویس:</b> <code>{escape_html(subscription.panel_username)}</code>\n"
            f"📊 <b>حجم ترافیک:</b> {traffic_str}\n"
            f"⏳ <b>تاریخ انقضا:</b> {expire_str}\n\n"
            "🔗 <b>لینک اتصال هوشمند (Subscription URL):</b>\n"
            f"<code>{escape_html(subscription.subscription_url)}</code>\n\n"
            "💡 <i>برای اتصال، لینک بالا را کپی کرده و در اپلیکیشن‌های V2Ray / Streisand / v2rayNG وارد کنید.</i>"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔗 باز کردن لینک اشتراک", url=subscription.subscription_url)],
                [
                    InlineKeyboardButton(text="📦 اشتراک‌های من", callback_data="menu:my_subs"),
                    InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="menu:home"),
                ],
            ]
        )
        try:
            await self.bot.send_message(
                chat_id=telegram_user_id,
                text=text,
                reply_markup=kb,
                disable_web_page_preview=True,
            )
            return True
        except TelegramAPIError as exc:
            logger.error("Failed to send subscription message to user %s: %s", telegram_user_id, exc)
            return False

    async def notify_admins_delivery_failure(
        self,
        public_order_id: str,
        telegram_user_id: int,
        error_text: str,
    ) -> None:
        text = (
            "⚠️ <b>هشدار سیستم: خطا در ساخت خودکار اشتراک پس از پرداخت موفق!</b>\n\n"
            f"🧾 <b>کد سفارش:</b> <code>{escape_html(public_order_id)}</code>\n"
            f"👤 <b>شناسه تلگرام مشتری:</b> <code>{telegram_user_id}</code>\n"
            f"❗ <b>جزئیات خطا:</b> <code>{escape_html(error_text[:300])}</code>\n\n"
            "🔄 <i>سفارش در وضعیت پرداخت‌شده باقی مانده و ربات به صورت خودکار مجدداً تلاش خواهد کرد.</i>"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔄 تلاش مجدد فوری", callback_data=f"admin:retry_order:{public_order_id}")]
            ]
        )
        for admin_id in self.admin_ids:
            try:
                await self.bot.send_message(chat_id=admin_id, text=text, reply_markup=kb)
            except TelegramAPIError as exc:
                logger.error("Failed to notify admin %s: %s", admin_id, exc)
