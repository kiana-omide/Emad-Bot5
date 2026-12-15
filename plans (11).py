from __future__ import annotations

from typing import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.database.models import Plan, Subscription


def build_plans_list_keyboard(plans: Sequence[Plan]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for plan in plans:
        label = f"💎 {plan.name} | {plan.traffic_gb}GB • {plan.duration_days} روز • {plan.price_stars} ⭐"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"plan:view:{plan.id}")])
    rows.append([InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_plan_detail_keyboard(plan_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🛒 خرید این اشتراک", callback_data=f"plan:confirm:{plan_id}")],
            [
                InlineKeyboardButton(text="🔙 بازگشت به لیست پلن‌ها", callback_data="menu:buy"),
                InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="menu:home"),
            ],
        ]
    )


def build_order_confirm_keyboard(plan_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⭐ تأیید نهایی و صدور فاکتور Stars", callback_data=f"plan:pay:{plan_id}")],
            [InlineKeyboardButton(text="❌ انصراف", callback_data=f"plan:view:{plan_id}")],
        ]
    )


def build_subscriptions_keyboard(subscriptions: Sequence[Subscription]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for sub in subscriptions:
        rows.append(
            [
                InlineKeyboardButton(text=f"🔑 {sub.panel_username}", callback_data=f"sub:detail:{sub.id}"),
                InlineKeyboardButton(text="🔗 باز کردن لینک اشتراک", url=sub.subscription_url),
            ]
        )
    rows.append([InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_single_subscription_keyboard(sub: Subscription) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔗 باز کردن لینک اشتراک", url=sub.subscription_url)],
            [
                InlineKeyboardButton(text="🔙 بازگشت به اشتراک‌های من", callback_data="menu:my_subs"),
                InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="menu:home"),
            ],
        ]
    )
