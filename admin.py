from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards.admin import (
    build_admin_dashboard_keyboard,
    build_admin_links_keyboard,
    build_admin_order_detail_keyboard,
    build_admin_orders_keyboard,
    build_admin_store_keyboard,
    build_group_selection_keyboard,
)
from app.bot.states.admin_states import AdminSettingStates
from app.config.settings import Settings
from app.database.engine import DatabaseManager
from app.database.models import Order
from app.database.repositories import OrderRepository, PlanRepository, SettingsRepository
from app.services.group_service import GroupService
from app.services.panel_client import PanelClient
from app.services.subscription_service import SubscriptionService
from app.utils.formatters import (
    escape_html,
    format_tehran_jalali,
    translate_order_status,
)
from app.utils.validators import is_valid_https_url

router = Router(name="admin")


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👑 <b>پنل مدیریت جامع EMAD × VIVA StoreBot</b>\n\n"
        "از طریق منوی زیر می‌توانید پلن‌ها، گروه‌های پنل EMAD، سفارش‌ها و تنظیمات فروشگاه را مدیریت کنید:",
        reply_markup=build_admin_dashboard_keyboard(),
    )


@router.callback_query(F.data == "admin:dashboard")
async def cb_admin_dashboard(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        return
    await state.clear()
    await callback.message.edit_text(
        "👑 <b>پنل مدیریت جامع EMAD × VIVA StoreBot</b>\n\n"
        "بخش مورد نظر خود را انتخاب کنید:",
        reply_markup=build_admin_dashboard_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.in_({"admin:store", "admin:sales_toggle"}))
async def cb_admin_store(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        sales_enabled = await set_repo.get_bool("sales_enabled", True)
        maintenance = await set_repo.get_bool("maintenance_mode", False)

    text = (
        "⚙️ <b>مدیریت وضعیت فروشگاه و محتوا</b>\n\n"
        f"🛍️ <b>وضعیت فروش:</b> {'🟢 فعال' if sales_enabled else '🔴 متوقف'}\n"
        f"🛠️ <b>حالت تعمیرات:</b> {'🟡 روشن' if maintenance else '⚪ خاموش'}"
    )
    await callback.message.edit_text(
        text,
        reply_markup=build_admin_store_keyboard(sales_enabled, maintenance),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:toggle_sales")
async def cb_toggle_sales(callback: CallbackQuery, db: DatabaseManager) -> None:
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        current = await set_repo.get_bool("sales_enabled", True)
        await set_repo.set("sales_enabled", "false" if current else "true")
    await cb_admin_store(callback, db)


@router.callback_query(F.data == "admin:toggle_maintenance")
async def cb_toggle_maintenance(callback: CallbackQuery, db: DatabaseManager) -> None:
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        current = await set_repo.get_bool("maintenance_mode", False)
        await set_repo.set("maintenance_mode", "false" if current else "true")
    await cb_admin_store(callback, db)


@router.callback_query(F.data == "admin:links")
async def cb_admin_links(
    callback: CallbackQuery,
    db: DatabaseManager,
    settings: Settings,
) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        channel_url = await set_repo.get("channel_url", settings.public_channel_url)
        support_url = await set_repo.get("support_url", settings.support_url)

    text = (
        "🔗 <b>تنظیمات کانال رسمی و پشتیبانی</b>\n\n"
        f"📢 <b>کانال فعلی:</b> {escape_html(channel_url)}\n"
        f"🆘 <b>پشتیبانی فعلی:</b> {escape_html(support_url)}"
    )
    await callback.message.edit_text(
        text,
        reply_markup=build_admin_links_keyboard(),
        disable_web_page_preview=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:edit_setting:"))
async def cb_edit_setting_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message or not callback.data:
        return
    key = callback.data.split(":")[2]
    labels = {
        "welcome_text": "✏️ متن جدید پیام خوش‌آمدگویی ربات را ارسال کنید:",
        "store_desc": "✏️ توضیحات کوتاه فروشگاه را ارسال کنید:",
        "rules_text": "📜 متن جدید قوانین فروشگاه را ارسال کنید:",
        "channel_url": "📢 لینک کامل کانال تلگرام را ارسال کنید (مثال: https://t.me/Viva_VPN_iran):",
        "support_url": "🆘 لینک کامل پشتیبانی تلگرام را ارسال کنید (مثال: https://t.me/Viva_VPN_iran):",
    }
    await state.set_state(AdminSettingStates.waiting_setting_value)
    await state.update_data(setting_key=key)
    await callback.message.edit_text(labels.get(key, "مقدار جدید را ارسال کنید:"))
    await callback.answer()


@router.message(AdminSettingStates.waiting_setting_value)
async def msg_save_setting_value(
    message: Message,
    db: DatabaseManager,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    key = str(data["setting_key"])
    val = (message.text or "").strip()
    if not val:
        await message.answer("❌ متن ارسالی نمی‌تواند خالی باشد:")
        return

    if key in {"channel_url", "support_url"} and not is_valid_https_url(val):
        await message.answer("❌ لینک وارد شده معتبر نیست. باید با https:// شروع شود:")
        return

    async with db.session() as session:
        await SettingsRepository(session).set(key, val)

    await state.clear()
    await message.answer(
        "✅ تنظیمات جدید با موفقیت ذخیره شد.",
        reply_markup=build_admin_dashboard_keyboard(),
    )


@router.callback_query(F.data.in_({"admin:groups", "admin:groups_refresh"}))
async def cb_admin_groups(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
) -> None:
    if not callback.message or not callback.data:
        return
    force_refresh = callback.data == "admin:groups_refresh"
    try:
        async with db.session() as session:
            if force_refresh:
                groups = await group_service.sync_groups(session)
            else:
                groups = await group_service.get_cached_groups(session)
            enabled_ids = await group_service.get_enabled_group_ids(session)
    except Exception as exc:
        await callback.answer(f"❌ خطا در دریافت گروه‌ها از EMAD: {exc}", show_alert=True)
        return

    if not groups:
        await callback.message.edit_text(
            "⚠️ <b>هیچ گروهی در پنل EMAD یافت نشد!</b>\n\n"
            "لطفاً ابتدا در پنل EMAD یک Group ایجاد کرده و سپس دکمه بروزرسانی را بزنید.",
            reply_markup=build_group_selection_keyboard(
                groups=[],
                selected_ids=[],
                callback_prefix="admin:grp_toggle",
                done_callback="admin:dashboard",
                back_callback="admin:dashboard",
            ),
        )
        await callback.answer()
        return

    text = (
        "👥 <b>مدیریت گروه‌های پنل EMAD</b>\n\n"
        "لیست گروه‌های واقعی دریافت‌شده از سرور EMAD:\n"
        "<i>می‌توانید گروه‌های مجاز را انتخاب یا بروزرسانی کنید:</i>"
    )
    kb = build_group_selection_keyboard(
        groups=groups,
        selected_ids=enabled_ids,
        callback_prefix="admin:grp_toggle",
        done_callback="admin:dashboard",
        back_callback="admin:dashboard",
    )
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer("بروزرسانی شد ✅" if force_refresh else "")


@router.callback_query(F.data.startswith("admin:grp_toggle:"))
async def cb_admin_group_toggle(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
) -> None:
    if not callback.message or not callback.data:
        return
    gid = int(callback.data.split(":")[2])
    async with db.session() as session:
        enabled_ids = await group_service.toggle_group(session, gid)
        groups = await group_service.get_cached_groups(session)

    kb = build_group_selection_keyboard(
        groups=groups,
        selected_ids=enabled_ids,
        callback_prefix="admin:grp_toggle",
        done_callback="admin:dashboard",
        back_callback="admin:dashboard",
    )
    await callback.message.edit_reply_markup(reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin:orders")
async def cb_admin_orders(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        orders = await OrderRepository(session).list_recent(limit=10)

    text = (
        "🧾 <b>مدیریت سفارش‌های مشتریان</b>\n\n"
        "آخرین سفارش‌های ثبت‌شده در سیستم (برای مشاهده جزئیات یا تلاش مجدد تحویل روی سفارش کلیک کنید):"
    )
    await callback.message.edit_text(text, reply_markup=build_admin_orders_keyboard(orders))
    await callback.answer()


@router.callback_query(F.data == "admin:order_search")
async def cb_admin_order_search_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        return
    await state.set_state(AdminSettingStates.waiting_order_search)
    await callback.message.edit_text(
        "🔍 <b>جستجوی سفارش</b>\n\n"
        "لطفاً کد عمومی سفارش را وارد کنید (مثال: <code>VV-A1B2C3D4</code>):"
    )
    await callback.answer()


@router.message(AdminSettingStates.waiting_order_search)
async def msg_admin_order_search(
    message: Message,
    db: DatabaseManager,
    state: FSMContext,
) -> None:
    code = (message.text or "").strip().upper()
    async with db.session() as session:
        order = await OrderRepository(session).get_by_public_id(code)
    await state.clear()

    if not order:
        await message.answer(
            f"❌ سفارشی با کد <code>{escape_html(code)}</code> یافت نشد.",
            reply_markup=build_admin_dashboard_keyboard(),
        )
        return

    await message.answer(
        _format_admin_order_text(order),
        reply_markup=build_admin_order_detail_keyboard(order),
    )


@router.callback_query(F.data.startswith("admin:order_view:"))
async def cb_admin_order_view(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message or not callback.data:
        return
    code = callback.data.split(":")[2]
    async with db.session() as session:
        order = await OrderRepository(session).get_by_public_id(code)
    if not order:
        await callback.answer("❌ سفارش یافت نشد.", show_alert=True)
        return

    await callback.message.edit_text(
        _format_admin_order_text(order),
        reply_markup=build_admin_order_detail_keyboard(order),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:order_sub_url:"))
async def cb_admin_order_sub_url(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message or not callback.data:
        return
    code = callback.data.split(":")[2]
    async with db.session() as session:
        order = await OrderRepository(session).get_by_public_id(code)
    if not order or not order.subscription:
        await callback.answer("❌ لینک اشتراک برای این سفارش ثبت نشده است.", show_alert=True)
        return

    await callback.message.answer(
        f"🔐 <b>لینک اشتراک سفارش {escape_html(order.public_order_id)} (دسترسی مدیر):</b>\n"
        f"<code>{escape_html(order.subscription.subscription_url)}</code>",
        disable_web_page_preview=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:retry_order:"))
async def cb_admin_retry_order(
    callback: CallbackQuery,
    db: DatabaseManager,
    subscription_service: SubscriptionService,
) -> None:
    if not callback.message or not callback.data:
        return
    code = callback.data.split(":")[2]
    async with db.session() as session:
        order = await OrderRepository(session).get_by_public_id(code)
        if not order:
            await callback.answer("❌ سفارش یافت نشد.", show_alert=True)
            return
        order_id = order.id

    await callback.answer("⚙️ در حال ارسال درخواست ساخت به EMAD...")
    sub = await subscription_service.fulfill_paid_order(order_id=order_id, notify_customer=True)
    async with db.session() as session:
        refreshed = await OrderRepository(session).get_by_id(order_id)

    if sub and refreshed:
        await callback.message.edit_text(
            "✅ <b>تحویل سفارش با موفقیت انجام شد و لینک برای مشتری ارسال گردید!</b>\n\n"
            + _format_admin_order_text(refreshed),
            reply_markup=build_admin_order_detail_keyboard(refreshed),
        )
    elif refreshed:
        await callback.message.edit_text(
            "⚠️ <b>تلاش مجدد ناموفق بود.</b> جزئیات خطا در زیر ثبت شده است:\n\n"
            + _format_admin_order_text(refreshed),
            reply_markup=build_admin_order_detail_keyboard(refreshed),
        )


def _format_admin_order_text(order: Order) -> str:
    snap = order.plan_snapshot or {}
    panel_user = order.subscription.panel_username if order.subscription else "هنوز ساخته نشده"
    err_line = f"\n❗ <b>آخرین خطا:</b> <code>{escape_html(order.last_error[:200])}</code>" if order.last_error else ""
    return (
        f"🧾 <b>جزئیات سفارش {escape_html(order.public_order_id)}</b>\n\n"
        f"👤 <b>شناسه مشتری:</b> <code>{order.telegram_user_id}</code>\n"
        f"📦 <b>پلن:</b> {escape_html(str(snap.get('name', '-')))}\n"
        f"💰 <b>مبلغ:</b> {order.amount} {order.currency}\n"
        f"📌 <b>وضعیت:</b> {translate_order_status(order.status)}\n"
        f"🔑 <b>نام کاربری در EMAD:</b> <code>{escape_html(panel_user)}</code>\n"
        f"🗓 <b>زمان ثبت:</b> {format_tehran_jalali(order.created_at)}\n"
        f"💳 <b>زمان پرداخت:</b> {format_tehran_jalali(order.paid_at)}\n"
        f"🎉 <b>زمان تحویل:</b> {format_tehran_jalali(order.delivered_at)}"
        f"{err_line}"
    )


@router.callback_query(F.data == "admin:sales")
async def cb_admin_sales(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        stats = await OrderRepository(session).sales_summary()
        active_plans = len(await PlanRepository(session).list_active())

    text = (
        "📊 <b>گزارش جامع فروش VIVA StoreBot</b>\n\n"
        f"🧾 <b>کل سفارش‌های ثبت‌شده:</b> {stats['total_orders']}\n"
        f"✅ <b>سفارش‌های تحویل‌شده موفق:</b> {stats['delivered_orders']}\n"
        f"⏳ <b>سفارش‌های در صف تحویل/بازیابی:</b> {stats['pending_delivery']}\n"
        f"⭐ <b>مجموع درآمد تأییدشده:</b> {stats['total_stars']:,} Stars\n"
        f"📦 <b>پلن‌های فعال:</b> {active_plans}"
    )
    await callback.message.edit_text(text, reply_markup=build_admin_dashboard_keyboard())
    await callback.answer()


@router.callback_query(F.data == "admin:emad_status")
async def cb_admin_emad_status(
    callback: CallbackQuery,
    panel_client: PanelClient,
) -> None:
    if not callback.message:
        return
    status = await panel_client.check_connection()
    if status["ok"]:
        text = (
            "🔌 <b>وضعیت اتصال به EMAD PANEL: متصل ✅</b>\n\n"
            f"🌐 <b>آدرس پنل:</b> <code>{escape_html(status['base_url'])}</code>\n"
            f"🔐 <b>روش احراز هویت:</b> {escape_html(status['auth_mode'])}\n"
            f"⚡ <b>زمان پاسخ‌گویی (Latency):</b> {status['latency_ms']} ms\n"
            f"👥 <b>تعداد گروه‌های قابل دسترس:</b> {status['groups_count']}\n"
            f"🏷 <b>نسخه/وضعیت هسته:</b> {escape_html(status['panel_version'])}"
        )
    else:
        text = (
            "🔌 <b>وضعیت اتصال به EMAD PANEL: خطا در اتصال ❌</b>\n\n"
            f"🌐 <b>آدرس پنل:</b> <code>{escape_html(status['base_url'])}</code>\n"
            f"🔐 <b>روش احراز هویت:</b> {escape_html(status['auth_mode'])}\n"
            f"❗ <b>جزئیات خطا:</b> <code>{escape_html(str(status['error']))}</code>\n\n"
            "💡 <i>بررسی کنید که EMAD_API_KEY با پیشوند pg_key_ در متغیرهای Railway به درستی تنظیم شده باشد.</i>"
        )
    await callback.message.edit_text(text, reply_markup=build_admin_dashboard_keyboard())
    await callback.answer()


@router.callback_query(F.data == "admin:diagnostics")
async def cb_admin_diagnostics(
    callback: CallbackQuery,
    db: DatabaseManager,
    panel_client: PanelClient,
    subscription_service: SubscriptionService,
    settings: Settings,
) -> None:
    if not callback.message:
        return
    db_ok = await db.health_check()
    panel_res = await panel_client.check_connection()
    recovered = await subscription_service.process_retry_queue(
        max_retries=settings.max_provision_retries
    )

    text = (
        "🛠️ <b>ابزارهای عیب‌یابی و سلامت سیستم</b>\n\n"
        f"🗄️ <b>پایگاه داده PostgreSQL:</b> {'🟢 متصل' if db_ok else '🔴 قطع'}\n"
        f"🔌 <b>ارتباط با پنل EMAD:</b> {'🟢 متصل (' + str(panel_res['latency_ms']) + 'ms)' if panel_res['ok'] else '🔴 خطا'}\n"
        f"🤖 <b>حالت دریافت آپدیت تلگرام:</b> Long Polling (Aiogram 3.x)\n"
        f"🔄 <b>سفارش‌های بازیابی‌شده در این بررسی:</b> {recovered}"
    )
    await callback.message.edit_text(text, reply_markup=build_admin_dashboard_keyboard())
    await callback.answer("بررسی سلامت انجام شد ✅")
