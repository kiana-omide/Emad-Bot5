from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def build_main_menu_keyboard(channel_url: str, support_url: str, is_admin: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="🛒 خرید اشتراک", callback_data="menu:buy")],
        [
            InlineKeyboardButton(text="📦 اشتراک‌های من", callback_data="menu:my_subs"),
            InlineKeyboardButton(text="🧾 سوابق خرید", callback_data="menu:history"),
        ],
        [
            InlineKeyboardButton(text="📢 کانال رسمی Viva", url=channel_url),
            InlineKeyboardButton(text="🆘 پشتیبانی", url=support_url),
        ],
        [InlineKeyboardButton(text="📜 قوانین", callback_data="menu:rules")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton(text="👑 پنل مدیریت فروشگاه", callback_data="admin:dashboard")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_back_home_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="menu:home")]]
    )
