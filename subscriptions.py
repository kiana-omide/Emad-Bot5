from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards.main import build_back_home_keyboard
from app.bot.keyboards.plans import (
    build_single_subscription_keyboard,
    build_subscriptions_keyboard,
)
from app.database.engine import DatabaseManager
from app.database.repositories import SubscriptionRepository
from app.utils.formatters import escape_html, format_tehran_jalali

router = Router(name="subscriptions")


@router.callback_query(F.data == "menu:my_subs")
async def cb_my_subscriptions(
    callback: CallbackQuery,
    db: DatabaseManager,
) -> None:
    if not callback.from_user or not callback.message:
        return
    async with db.session() as session:
        sub_repo = SubscriptionRepository(session)
        subs = await sub_repo.list_by_user(callback.from_user.id)

    if not subs:
        await callback.message.edit_text(
            "📦 <b>اشتراک‌های من</b>\n\n"
            "شما در حال حاضر اشتراک فعالی ندارید.\n"
            "از بخش «🛒 خرید اشتراک» می‌توانید اشتراک جدید تهیه کنید.",
            reply_markup=build_back_home_keyboard(),
        )
        await callback.answer()
        return

    lines = ["📦 <b>اشتراک‌های خریداری‌شده شما:</b>\n"]
    for s in subs[:10]:
        plan_name = (s.order.plan_snapshot or {}).get("name", "اشتراک VIVA") if s.order else "اشتراک VIVA"
        traffic_gb = int(s.traffic_limit // (1024**3)) if s.traffic_limit else 0
        traffic_str = f"{traffic_gb} گیگابایت" if traffic_gb > 0 else "نامحدود"
        exp_str = format_tehran_jalali(s.expires_at)
        status_fa = "🟢 فعال" if s.status == "active" else f"🟡 {escape_html(s.status)}"
        lines.append(
            f"👤 <b>نام کاربری:</b> <code>{escape_html(s.panel_username)}</code>\n"
            f"📦 <b>پلن:</b> {escape_html(str(plan_name))}\n"
            f"📊 <b>حجم کل:</b> {traffic_str} | ⏳ <b>انقضا:</b> {exp_str}\n"
            f"📌 <b>وضعیت:</b> {status_fa}\n"
        )

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=build_subscriptions_keyboard(subs[:10]),
        disable_web_page_preview=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sub:detail:"))
async def cb_subscription_detail(
    callback: CallbackQuery,
    db: DatabaseManager,
) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        return
    sub_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        sub_repo = SubscriptionRepository(session)
        sub = await sub_repo.get_by_id_for_user(sub_id, callback.from_user.id)

    if not sub:
        await callback.answer("⛔ اشتراک یافت نشد یا متعلق به شما نیست.", show_alert=True)
        return

    plan_name = (sub.order.plan_snapshot or {}).get("name", "اشتراک VIVA") if sub.order else "اشتراک VIVA"
    traffic_gb = int(sub.traffic_limit // (1024**3)) if sub.traffic_limit else 0
    traffic_str = f"{traffic_gb} گیگابایت" if traffic_gb > 0 else "نامحدود"
    exp_str = format_tehran_jalali(sub.expires_at)

    text = (
        "🔑 <b>جزئیات کامل اشتراک VIVA VPN</b>\n\n"
        f"👤 <b>نام کاربری:</b> <code>{escape_html(sub.panel_username)}</code>\n"
        f"📦 <b>پلن:</b> {escape_html(str(plan_name))}\n"
        f"📊 <b>حجم کل:</b> {traffic_str}\n"
        f"⏳ <b>تاریخ انقضا:</b> {exp_str}\n"
        f"📌 <b>وضعیت:</b> {'🟢 فعال' if sub.status == 'active' else escape_html(sub.status)}\n\n"
        "🔗 <b>لینک اشتراک (Subscription URL):</b>\n"
        f"<code>{escape_html(sub.subscription_url)}</code>"
    )
    await callback.message.edit_text(
        text,
        reply_markup=build_single_subscription_keyboard(sub),
        disable_web_page_preview=True,
    )
    await callback.answer()
