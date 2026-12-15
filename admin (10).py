from __future__ import annotations

from typing import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.database.models import Order, Plan
from app.services.panel_client import PanelGroup


def build_admin_dashboard_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⚙️ مدیریت فروشگاه", callback_data="admin:store"),
                InlineKeyboardButton(text="📦 مدیریت پلن‌ها", callback_data="admin:plans"),
            ],
            [
                InlineKeyboardButton(text="👥 مدیریت گروه‌ها", callback_data="admin:groups"),
                InlineKeyboardButton(text="🧾 مدیریت سفارش‌ها", callback_data="admin:orders"),
            ],
            [
                InlineKeyboardButton(text="📊 گزارش فروش", callback_data="admin:sales"),
                InlineKeyboardButton(text="🔗 تنظیمات کانال و پشتیبانی", callback_data="admin:links"),
            ],
            [
                InlineKeyboardButton(text="🔌 اتصال به EMAD", callback_data="admin:emad_status"),
                InlineKeyboardButton(text="🛍️ وضعیت فروش", callback_data="admin:sales_toggle"),
            ],
            [InlineKeyboardButton(text="🛠️ ابزارهای عیب‌یابی", callback_data="admin:diagnostics")],
            [InlineKeyboardButton(text="🏠 بازگشت به منوی مشتری", callback_data="menu:home")],
        ]
    )


def build_admin_store_keyboard(sales_enabled: bool, maintenance_mode: bool) -> InlineKeyboardMarkup:
    sales_label = "🟢 فروش: فعال (تغییر)" if sales_enabled else "🔴 فروش: غیرفعال (تغییر)"
    maint_label = "🟡 حالت تعمیرات: روشن (تغییر)" if maintenance_mode else "⚪ حالت تعمیرات: خاموش (تغییر)"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=sales_label, callback_data="admin:toggle_sales")],
            [InlineKeyboardButton(text=maint_label, callback_data="admin:toggle_maintenance")],
            [
                InlineKeyboardButton(text="✏️ متن خوش‌آمدگویی", callback_data="admin:edit_setting:welcome_text"),
                InlineKeyboardButton(text="✏️ توضیحات فروشگاه", callback_data="admin:edit_setting:store_desc"),
            ],
            [InlineKeyboardButton(text="📜 ویرایش متن قوانین", callback_data="admin:edit_setting:rules_text")],
            [InlineKeyboardButton(text="🔙 بازگشت به پنل مدیریت", callback_data="admin:dashboard")],
        ]
    )


def build_admin_links_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📢 تغییر لینک کانال عمومی", callback_data="admin:edit_setting:channel_url")],
            [InlineKeyboardButton(text="🆘 تغییر لینک پشتیبانی", callback_data="admin:edit_setting:support_url")],
            [InlineKeyboardButton(text="🔙 بازگشت به پنل مدیریت", callback_data="admin:dashboard")],
        ]
    )


def build_admin_plans_keyboard(plans: Sequence[Plan]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ افزودن پلن جدید", callback_data="admin:plan_add")]
    ]
    for plan in plans:
        status_icon = "🟢" if plan.is_active else "🔴"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{status_icon} {plan.name} ({plan.traffic_gb}GB | {plan.price_stars}⭐)",
                    callback_data=f"admin:plan_edit_menu:{plan.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🔙 بازگشت به پنل مدیریت", callback_data="admin:dashboard")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_admin_plan_detail_keyboard(plan: Plan) -> InlineKeyboardMarkup:
    toggle_text = "🔴 غیرفعال کردن پلن" if plan.is_active else "🟢 فعال کردن پلن"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ تغییر نام", callback_data=f"admin:plan_field:{plan.id}:name"),
                InlineKeyboardButton(text="💰 تغییر قیمت (Stars)", callback_data=f"admin:plan_field:{plan.id}:price"),
            ],
            [
                InlineKeyboardButton(text="📊 تغییر حجم (GB)", callback_data=f"admin:plan_field:{plan.id}:traffic"),
                InlineKeyboardButton(text="⏳ تغییر مدت (روز)", callback_data=f"admin:plan_field:{plan.id}:duration"),
            ],
            [InlineKeyboardButton(text="👥 تغییر گروه EMAD", callback_data=f"admin:plan_groups:{plan.id}")],
            [
                InlineKeyboardButton(text=toggle_text, callback_data=f"admin:plan_toggle:{plan.id}"),
                InlineKeyboardButton(text="🗑️ حذف پلن", callback_data=f"admin:plan_delete:{plan.id}"),
            ],
            [InlineKeyboardButton(text="🔙 بازگشت به لیست پلن‌ها", callback_data="admin:plans")],
        ]
    )


def build_group_selection_keyboard(
    groups: list[PanelGroup],
    selected_ids: list[int],
    callback_prefix: str,
    done_callback: str,
    back_callback: str,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    selected_set = set(selected_ids)
    for g in groups:
        mark = "✅" if g.id in selected_set else "⬜"
        rows.append(
            [InlineKeyboardButton(text=f"{mark} {g.name} (ID: {g.id})", callback_data=f"{callback_prefix}:{g.id}")]
        )
    rows.append([InlineKeyboardButton(text="🔄 بروزرسانی گروه‌ها از EMAD", callback_data="admin:groups_refresh")])
    rows.append(
        [
            InlineKeyboardButton(text="💾 تأیید انتخاب", callback_data=done_callback),
            InlineKeyboardButton(text="🔙 بازگشت", callback_data=back_callback),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_admin_orders_keyboard(orders: Sequence[Order]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="🔍 جستجوی سفارش با کد (VV-...)", callback_data="admin:order_search")]
    ]
    for o in orders[:10]:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🧾 {o.public_order_id} | {o.amount}⭐ | {o.status}",
                    callback_data=f"admin:order_view:{o.public_order_id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🔙 بازگشت به پنل مدیریت", callback_data="admin:dashboard")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_admin_order_detail_keyboard(order: Order) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if order.status in {"payment_confirmed", "delivery_failed"}:
        rows.append(
            [InlineKeyboardButton(text="🔄 تلاش مجدد تحویل در EMAD", callback_data=f"admin:retry_order:{order.public_order_id}")]
        )
    if order.subscription is not None:
        rows.append(
            [InlineKeyboardButton(text="🔗 مشاهده لینک اشتراک (مخصوص مدیر)", callback_data=f"admin:order_sub_url:{order.public_order_id}")]
        )
    rows.append([InlineKeyboardButton(text="🔙 بازگشت به سفارش‌ها", callback_data="admin:orders")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
