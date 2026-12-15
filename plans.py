from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards.admin import (
    build_admin_plan_detail_keyboard,
    build_admin_plans_keyboard,
    build_group_selection_keyboard,
)
from app.bot.states.plan_states import PlanCreateStates, PlanEditStates
from app.database.engine import DatabaseManager
from app.database.repositories import PlanRepository
from app.services.group_service import GroupService
from app.utils.formatters import escape_html, format_duration_days, format_stars, format_traffic_gb
from app.utils.validators import parse_positive_int

router = Router(name="admin_plans")


@router.callback_query(F.data == "admin:plans")
async def cb_admin_plans(
    callback: CallbackQuery,
    db: DatabaseManager,
    state: FSMContext,
) -> None:
    if not callback.message:
        return
    await state.clear()
    async with db.session() as session:
        plans = await PlanRepository(session).list_all()

    text = (
        "📦 <b>مدیریت پلن‌های اشتراک VIVA</b>\n\n"
        f"تعداد کل پلن‌های ثبت‌شده: <b>{len(plans)}</b>\n"
        "برای ویرایش، تغییر وضعیت یا حذف هر پلن، روی آن کلیک کنید:"
    )
    await callback.message.edit_text(text, reply_markup=build_admin_plans_keyboard(plans))
    await callback.answer()


@router.callback_query(F.data == "admin:plan_add")
async def cb_admin_plan_add_start(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
    state: FSMContext,
) -> None:
    if not callback.message:
        return
    async with db.session() as session:
        groups = await group_service.get_cached_groups(session)
    if not groups:
        await callback.answer(
            "⚠️ ابتدا از بخش «مدیریت گروه‌ها» گروه‌های پنل EMAD را همگام‌سازی کنید.",
            show_alert=True,
        )
        return

    await state.clear()
    await state.set_state(PlanCreateStates.waiting_name)
    await callback.message.edit_text(
        "➕ <b>ساخت پلن جدید (مرحله ۱ از ۵)</b>\n\n"
        "لطفاً <b>نام پلن</b> را ارسال کنید (مثال: <code>VIVA PRO 50GB</code>):"
    )
    await callback.answer()


@router.message(PlanCreateStates.waiting_name)
async def msg_plan_name(message: Message, state: FSMContext) -> None:
    if not message.text or len(message.text.strip()) < 2:
        await message.answer("❌ نام پلن باید حداقل ۲ کاراکتر باشد. مجدداً ارسال کنید:")
        return
    await state.update_data(name=message.text.strip()[:100])
    await state.set_state(PlanCreateStates.waiting_traffic_gb)
    await message.answer(
        "📊 <b>مرحله ۲ از ۵:</b>\n"
        "لطفاً <b>حجم ترافیک پلن به گیگابایت (GB)</b> را به صورت عدد وارد کنید (مثال: <code>50</code>):"
    )


@router.message(PlanCreateStates.waiting_traffic_gb)
async def msg_plan_traffic(message: Message, state: FSMContext) -> None:
    val = parse_positive_int(message.text or "", min_val=1, max_val=10000)
    if val is None:
        await message.answer("❌ لطفاً یک عدد صحیح معتبر برای حجم (GB) وارد کنید:")
        return
    await state.update_data(traffic_gb=val)
    await state.set_state(PlanCreateStates.waiting_duration_days)
    await message.answer(
        "⏳ <b>مرحله ۳ از ۵:</b>\n"
        "لطفاً <b>مدت اعتبار پلن به روز</b> را وارد کنید (مثال: <code>30</code>):"
    )


@router.message(PlanCreateStates.waiting_duration_days)
async def msg_plan_duration(message: Message, state: FSMContext) -> None:
    val = parse_positive_int(message.text or "", min_val=1, max_val=3650)
    if val is None:
        await message.answer("❌ لطفاً یک عدد صحیح معتبر برای مدت اعتبار (روز) وارد کنید:")
        return
    await state.update_data(duration_days=val)
    await state.set_state(PlanCreateStates.waiting_price_stars)
    await message.answer(
        "⭐ <b>مرحله ۴ از ۵:</b>\n"
        "لطفاً <b>قیمت پلن به ستاره تلگرام (Telegram Stars)</b> را وارد کنید (مثال: <code>150</code>):"
    )


@router.message(PlanCreateStates.waiting_price_stars)
async def msg_plan_price(
    message: Message,
    db: DatabaseManager,
    group_service: GroupService,
    state: FSMContext,
) -> None:
    val = parse_positive_int(message.text or "", min_val=1, max_val=100000)
    if val is None:
        await message.answer("❌ لطفاً یک عدد صحیح معتبر برای قیمت (Stars) وارد کنید:")
        return
    await state.update_data(price_stars=val, selected_group_ids=[])
    await state.set_state(PlanCreateStates.waiting_group_selection)

    async with db.session() as session:
        groups = await group_service.get_cached_groups(session)

    kb = build_group_selection_keyboard(
        groups=groups,
        selected_ids=[],
        callback_prefix="admin:newplan_grp",
        done_callback="admin:newplan_save",
        back_callback="admin:plans",
    )
    await message.answer(
        "👥 <b>مرحله ۵ از ۵: انتخاب گروه(های) پنل EMAD</b>\n\n"
        "گروه‌هایی که کاربران این پلن در آن‌ها ساخته می‌شوند را انتخاب کرده و سپس «💾 تأیید انتخاب» را بزنید:",
        reply_markup=kb,
    )


@router.callback_query(PlanCreateStates.waiting_group_selection, F.data.startswith("admin:newplan_grp:"))
async def cb_new_plan_toggle_group(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
    state: FSMContext,
) -> None:
    if not callback.message or not callback.data:
        return
    gid = int(callback.data.split(":")[2])
    data = await state.get_data()
    selected: list[int] = list(data.get("selected_group_ids", []))
    if gid in selected:
        selected.remove(gid)
    else:
        selected.append(gid)
    await state.update_data(selected_group_ids=selected)

    async with db.session() as session:
        groups = await group_service.get_cached_groups(session)

    kb = build_group_selection_keyboard(
        groups=groups,
        selected_ids=selected,
        callback_prefix="admin:newplan_grp",
        done_callback="admin:newplan_save",
        back_callback="admin:plans",
    )
    await callback.message.edit_reply_markup(reply_markup=kb)
    await callback.answer()


@router.callback_query(PlanCreateStates.waiting_group_selection, F.data == "admin:newplan_save")
async def cb_new_plan_save(
    callback: CallbackQuery,
    db: DatabaseManager,
    state: FSMContext,
) -> None:
    if not callback.message:
        return
    data = await state.get_data()
    selected_groups: list[int] = list(data.get("selected_group_ids", []))
    if not selected_groups:
        await callback.answer("⚠️ حداقل یک گروه EMAD را انتخاب کنید!", show_alert=True)
        return

    async with db.session() as session:
        plan_repo = PlanRepository(session)
        await plan_repo.create(
            name=data["name"],
            description=None,
            traffic_gb=int(data["traffic_gb"]),
            duration_days=int(data["duration_days"]),
            price_stars=int(data["price_stars"]),
            panel_group_ids=selected_groups,
            is_active=True,
        )
        plans = await plan_repo.list_all()

    await state.clear()
    await callback.message.edit_text(
        "✅ <b>پلن جدید با موفقیت ساخته و در فروشگاه فعال شد!</b>",
        reply_markup=build_admin_plans_keyboard(plans),
    )
    await callback.answer("ذخیره شد ✅")


@router.callback_query(F.data.startswith("admin:plan_edit_menu:"))
async def cb_admin_plan_detail(
    callback: CallbackQuery,
    db: DatabaseManager,
    state: FSMContext,
) -> None:
    if not callback.message or not callback.data:
        return
    if state:
        await state.clear()
    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        plan = await PlanRepository(session).get_by_id(plan_id)
    if not plan:
        await callback.answer("❌ پلن یافت نشد.", show_alert=True)
        return

    text = (
        f"⚙️ <b>مدیریت پلن: {escape_html(plan.name)}</b>\n\n"
        f"📊 <b>حجم:</b> {format_traffic_gb(plan.traffic_gb)}\n"
        f"⏳ <b>مدت:</b> {format_duration_days(plan.duration_days)}\n"
        f"💰 <b>قیمت:</b> {format_stars(plan.price_stars)}\n"
        f"👥 <b>شناسه گروه‌های EMAD:</b> <code>{plan.panel_group_ids}</code>\n"
        f"📌 <b>وضعیت:</b> {'🟢 فعال' if plan.is_active else '🔴 غیرفعال'}"
    )
    await callback.message.edit_text(text, reply_markup=build_admin_plan_detail_keyboard(plan))
    await callback.answer()


@router.callback_query(F.data.startswith("admin:plan_toggle:"))
async def cb_admin_plan_toggle(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message or not callback.data:
        return
    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        plan = await PlanRepository(session).get_by_id(plan_id)
        if not plan:
            await callback.answer("❌ پلن یافت نشد.", show_alert=True)
            return
        plan.is_active = not plan.is_active

    await cb_admin_plan_detail(callback, db, None)  # type: ignore[arg-type]


@router.callback_query(F.data.startswith("admin:plan_delete:"))
async def cb_admin_plan_delete(callback: CallbackQuery, db: DatabaseManager) -> None:
    if not callback.message or not callback.data:
        return
    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        repo = PlanRepository(session)
        await repo.delete(plan_id)
        plans = await repo.list_all()

    await callback.message.edit_text(
        "🗑️ <b>پلن با موفقیت حذف شد.</b>",
        reply_markup=build_admin_plans_keyboard(plans),
    )
    await callback.answer("حذف شد")


@router.callback_query(F.data.startswith("admin:plan_field:"))
async def cb_admin_plan_field_prompt(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not callback.message or not callback.data:
        return
    _, _, plan_id_str, field = callback.data.split(":")
    prompts = {
        "name": "✏️ نام جدید پلن را ارسال کنید:",
        "price": "💰 قیمت جدید پلن را به Stars (عدد صحیح) وارد کنید:",
        "traffic": "📊 حجم جدید پلن را به گیگابایت (عدد صحیح) وارد کنید:",
        "duration": "⏳ مدت اعتبار جدید را به روز (عدد صحیح) وارد کنید:",
    }
    await state.set_state(PlanEditStates.waiting_new_value)
    await state.update_data(edit_plan_id=int(plan_id_str), edit_field=field)
    await callback.message.edit_text(prompts.get(field, "مقدار جدید را وارد کنید:"))
    await callback.answer()


@router.message(PlanEditStates.waiting_new_value)
async def msg_admin_plan_field_save(
    message: Message,
    db: DatabaseManager,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    plan_id = int(data["edit_plan_id"])
    field = str(data["edit_field"])
    raw = (message.text or "").strip()

    async with db.session() as session:
        plan = await PlanRepository(session).get_by_id(plan_id)
        if not plan:
            await state.clear()
            await message.answer("❌ پلن یافت نشد.")
            return

        if field == "name":
            if len(raw) < 2:
                await message.answer("❌ نام پلن باید حداقل ۲ کاراکتر باشد:")
                return
            plan.name = raw[:100]
        elif field == "price":
            val = parse_positive_int(raw, 1, 100000)
            if val is None:
                await message.answer("❌ عدد معتبر وارد کنید:")
                return
            plan.price_stars = val
        elif field == "traffic":
            val = parse_positive_int(raw, 1, 10000)
            if val is None:
                await message.answer("❌ عدد معتبر وارد کنید:")
                return
            plan.traffic_gb = val
        elif field == "duration":
            val = parse_positive_int(raw, 1, 3650)
            if val is None:
                await message.answer("❌ عدد معتبر وارد کنید:")
                return
            plan.duration_days = val

    await state.clear()
    await message.answer(
        "✅ تغییرات پلن با موفقیت ذخیره شد.",
        reply_markup=build_admin_plan_detail_keyboard(plan),
    )


@router.callback_query(F.data.startswith("admin:plan_groups:"))
async def cb_admin_plan_groups(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
) -> None:
    if not callback.message or not callback.data:
        return
    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        plan = await PlanRepository(session).get_by_id(plan_id)
        if not plan:
            await callback.answer("❌ پلن یافت نشد.", show_alert=True)
            return
        groups = await group_service.get_cached_groups(session)
        selected = list(plan.panel_group_ids)

    kb = build_group_selection_keyboard(
        groups=groups,
        selected_ids=selected,
        callback_prefix=f"admin:editplan_grp:{plan_id}",
        done_callback=f"admin:plan_edit_menu:{plan_id}",
        back_callback=f"admin:plan_edit_menu:{plan_id}",
    )
    await callback.message.edit_text(
        f"👥 <b>انتخاب گروه‌های EMAD برای پلن {escape_html(plan.name)}:</b>",
        reply_markup=kb,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:editplan_grp:"))
async def cb_admin_plan_group_toggle(
    callback: CallbackQuery,
    db: DatabaseManager,
    group_service: GroupService,
) -> None:
    if not callback.message or not callback.data:
        return
    _, _, plan_id_str, gid_str = callback.data.split(":")
    plan_id = int(plan_id_str)
    gid = int(gid_str)

    async with db.session() as session:
        plan = await PlanRepository(session).get_by_id(plan_id)
        if not plan:
            return
        current = list(plan.panel_group_ids)
        if gid in current:
            if len(current) == 1:
                await callback.answer("⚠️ هر پلن باید حداقل یک گروه داشته باشد.", show_alert=True)
                return
            current.remove(gid)
        else:
            current.append(gid)
        plan.panel_group_ids = current
        groups = await group_service.get_cached_groups(session)

    kb = build_group_selection_keyboard(
        groups=groups,
        selected_ids=current,
        callback_prefix=f"admin:editplan_grp:{plan_id}",
        done_callback=f"admin:plan_edit_menu:{plan_id}",
        back_callback=f"admin:plan_edit_menu:{plan_id}",
    )
    await callback.message.edit_reply_markup(reply_markup=kb)
    await callback.answer()
