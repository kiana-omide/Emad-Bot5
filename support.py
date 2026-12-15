from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards.main import build_back_home_keyboard
from app.config.settings import Settings
from app.database.engine import DatabaseManager
from app.database.repositories import SettingsRepository
from app.utils.formatters import escape_html

router = Router(name="support")

DEFAULT_RULES = (
    "📜 <b>قوانین و مقررات استفاده از سرویس VIVA VPN</b>\n\n"
    "1️⃣ تمامی اشتراک‌ها صرفاً جهت دسترسی آزاد و امن به اینترنت آزاد ارائه می‌شوند.\n"
    "2️⃣ تحویل سرویس بلافاصله پس از پرداخت موفق Telegram Stars به صورت خودکار انجام می‌شود.\n"
    "3️⃣ از اشتراک‌گذاری لینک اختصاصی خود با افراد متفرقه خودداری فرمایید.\n"
    "4️⃣ در صورت بروز هرگونه مشکل فنی، تیم پشتیبانی همواره پاسخگوی شماست."
)


@router.callback_query(F.data == "menu:rules")
async def cb_rules(
    callback: CallbackQuery,
    db: DatabaseManager,
    settings: Settings,
) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        rules_text = await set_repo.get("rules_text", DEFAULT_RULES)
        channel_url = await set_repo.get("channel_url", settings.public_channel_url)
        support_url = await set_repo.get("support_url", settings.support_url)

    text = (
        f"{rules_text}\n\n"
        f"📢 <b>کانال رسمی:</b> {escape_html(channel_url)}\n"
        f"🆘 <b>پشتیبانی:</b> {escape_html(support_url)}"
    )
    await callback.message.edit_text(
        text,
        reply_markup=build_back_home_keyboard(),
        disable_web_page_preview=True,
    )
    await callback.answer()
