from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards.main import build_back_home_keyboard
from app.bot.keyboards.plans import (
    build_order_confirm_keyboard,
    build_plan_detail_keyboard,
    build_plans_list_keyboard,
)
from app.database.engine import DatabaseManager
from app.database.repositories import OrderRepository, PlanRepository, SettingsRepository
from app.services.group_service import GroupService
from app.utils.formatters import (
    escape_html,
    format_duration_days,
    format_stars,
    format_tehran_jalali,
    format_traffic_gb,
    translate_order_status,
)

router = Router(name="customers")


@router.callback_query(F.data == "menu:buy")
async def cb_buy_menu(
    callback: CallbackQuery,
    db: DatabaseManager,
    is_admin: bool = False,
) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        sales_enabled = await set_repo.get_bool("sales_enabled", True)
        maintenance = await set_repo.get_bool("maintenance_mode", False)

        if (not sales_enabled or maintenance) and not is_admin:
            await callback.message.edit_text(
                "⛔ <b>فروش اشتراک موقتاً غیرفعال است.</b>\n\n"
                "لطفاً دقایقی دیگر مجدداً تلاش کنید یا از کانال رسمی VIVA اطلاع‌رسانی‌ها را دنبال نمایید.",
                reply_markup=build_back_home_keyboard(),
            )
            await callback.answer()
            return

        plan_repo = PlanRepository(session)
        plans = await plan_repo.list_active()

    if not plans:
        await callback.message.edit_text(
            "📭 <b>در حال حاضر هیچ پلن فعالی در فروشگاه ثبت نشده است.</b>\n\n"
            "لطفاً بعداً مراجعه فرمایید.",
            reply_markup=build_back_home_keyboard(),
        )
        await callback.answer()
        return

    text = (
        "🛒 <b>خرید اشتراک پرسرعت VIVA VPN</b>\n\n"
        "یکی از پلن‌های زیر را انتخاب کنید تا جزئیات کامل و فاکتور پرداخت نمایش داده شود:"
    )
    await callback.message.edit_text(text, reply_markup=build_plans_list_keyboard(plans))
    await callback.answer()


@router.callback_query(F.data.startswith("plan:view:"))
async def cb_plan_view(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
) -> None:
    if not callback.message or not callback.data:
        return
    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        plan_repo = PlanRepository(session)
        plan = await plan_repo.get_by_id(plan_id)
        if not plan or not plan.is_active:
            await callback.answer("❌ این پلن دیگر موجود نیست.", show_alert=True)
            return
        cached_groups = await group_service.get_cached_groups(session)
        group_map = {g.id: g.name for g in cached_groups}

    group_names = [group_map.get(gid, f"گروه #{gid}") for gid in plan.panel_group_ids]
    groups_str = "، ".join(group_names) if group_names else "پیش‌فرض پنل"

    text = (
        "┌──────────────────────┐\n"
        f"💎 <b>{escape_html(plan.name)}</b>\n"
        f"📊 <b>حجم:</b> {format_traffic_gb(plan.traffic_gb)}\n"
        f"⏳ <b>مدت:</b> {format_duration_days(plan.duration_days)}\n"
        f"💰 <b>قیمت:</b> {format_stars(plan.price_stars)}\n"
        f"🌐 <b>گروه سرویس:</b> {escape_html(groups_str)}\n"
        "📦 <b>وضعیت:</b> موجود (تحویل آنی)\n"
        "└──────────────────────┘\n"
    )
    if plan.description:
        text += f"\n📝 <i>{escape_html(plan.description)}</i>"

    await callback.message.edit_text(text, reply_markup=build_plan_detail_keyboard(plan.id))
    await callback.answer()


@router.callback_query(F.data.startswith("plan:confirm:"))
async def cb_plan_confirm(
    callback: CallbackQuery,
    db: DatabaseManager,
) -> None:
    if not callback.message or not callback.data:
        return
    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        plan_repo = PlanRepository(session)
        plan = await plan_repo.get_by_id(plan_id)
        if not plan or not plan.is_active:
            await callback.answer("❌ این پلن در دسترس نیست.", show_alert=True)
            return

    text = (
        "🧾 <b>پیش‌فاکتور و تأیید نهایی سفارش</b>\n\n"
        f"📦 <b>پلن انتخابی:</b> {escape_html(plan.name)}\n"
        f"📊 <b>حجم ترافیک:</b> {format_traffic_gb(plan.traffic_gb)}\n"
        f"⏳ <b>مدت اعتبار:</b> {format_duration_days(plan.duration_days)}\n"
        f"⭐ <b>مبلغ قابل پرداخت:</b> {format_stars(plan.price_stars)}\n\n"
        "⚡ <i>بلافاصله پس از تکمیل پرداخت ستاره تلگرام، اشتراک شما به صورت خودکار ساخته و ارسال می‌شود.</i>"
    )
    await callback.message.edit_text(text, reply_markup=build_order_confirm_keyboard(plan.id))
    await callback.answer()


@router.callback_query(F.data == "menu:history")
async def cb_purchase_history(
    callback: CallbackQuery,
    db: DatabaseManager,
) -> None:
    if not callback.from_user or not callback.message:
        return
    async with db.session() as session:
        order_repo = OrderRepository(session)
        orders = await order_repo.list_by_user(callback.from_user.id, limit=12)

    if not orders:
        await callback.message.edit_text(
            "🧾 <b>سوابق خرید شما</b>\n\n"
            "شما تاکنون سفارشی ثبت نکرده‌اید.",
            reply_markup=build_back_home_keyboard(),
        )
        await callback.answer()
        return

    lines = ["🧾 <b>سوابق خرید اخیر شما:</b>\n"]
    for o in orders:
        plan_name = (o.plan_snapshot or {}).get("name", "اشتراک VIVA")
        status_label = translate_order_status(o.status)
        date_str = format_tehran_jalali(o.created_at)
        lines.append(
            f"▫️ <b>کد سفارش:</b> <code>{escape_html(o.public_order_id)}</code>\n"
            f"   📦 پلن: {escape_html(str(plan_name))} ({o.amount} ⭐)\n"
            f"   📌 وضعیت: {status_label}\n"
            f"   🗓 تاریخ: {date_str}\n"
        )

    await callback.message.edit_text("\n".join(lines), reply_markup=build_back_home_keyboard())
    await callback.answer()
