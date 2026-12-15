from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards.main import build_main_menu_keyboard
from app.config.settings import Settings
from app.database.engine import DatabaseManager
from app.database.repositories import CustomerRepository, SettingsRepository
from app.utils.formatters import escape_html

router = Router(name="start")

DEFAULT_WELCOME = (
    "🌟 <b>به فروشگاه رسمی VIVA VPN خوش آمدید!</b>\n\n"
    "🚀 اتصال پرسرعت، پایدار و بدون قطعی با زیرساخت اختصاصی <b>EMAD PANEL</b>\n"
    "⚡ تحویل آنی و کاملاً خودکار بلافاصله پس از پرداخت با <b>Telegram Stars</b>\n\n"
    "لطفاً یکی از گزینه‌های زیر را انتخاب کنید:"
)


async def _render_home(
    db: DatabaseManager,
    settings: Settings,
    user_id: int,
    username: str | None,
    first_name: str | None,
    is_admin: bool,
) -> tuple[str, object]:
    async with db.session() as session:
        cust_repo = CustomerRepository(session)
        await cust_repo.upsert(telegram_id=user_id, username=username, first_name=first_name)
        set_repo = SettingsRepository(session)
        welcome_text = await set_repo.get("welcome_text", DEFAULT_WELCOME)
        store_desc = await set_repo.get("store_desc", "")
        channel_url = await set_repo.get("channel_url", settings.public_channel_url)
        support_url = await set_repo.get("support_url", settings.support_url)
        maintenance = await set_repo.get_bool("maintenance_mode", False)

    body = welcome_text
    if store_desc:
        body += f"\n\nℹ️ {escape_html(store_desc)}"
    if maintenance and not is_admin:
        body += "\n\n🛠 <i>فروشگاه موقتاً در حالت به‌روزرسانی است.</i>"

    kb = build_main_menu_keyboard(
        channel_url=channel_url,
        support_url=support_url,
        is_admin=is_admin,
    )
    return body, kb


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    db: DatabaseManager,
    settings: Settings,
    is_admin: bool = False,
) -> None:
    if not message.from_user:
        return
    text, kb = await _render_home(
        db=db,
        settings=settings,
        user_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        is_admin=is_admin,
    )
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "menu:home")
async def cb_home(
    callback: CallbackQuery,
    db: DatabaseManager,
    settings: Settings,
    is_admin: bool = False,
) -> None:
    if not callback.from_user or not callback.message:
        return
    text, kb = await _render_home(
        db=db,
        settings=settings,
        user_id=callback.from_user.id,
        username=callback.from_user.username,
        first_name=callback.from_user.first_name,
        is_admin=is_admin,
    )
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()
