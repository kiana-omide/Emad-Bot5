from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery

from app.database.engine import DatabaseManager
from app.database.repositories import PlanRepository, SettingsRepository
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService
from app.services.subscription_service import SubscriptionService

logger = logging.getLogger(__name__)
router = Router(name="payments")


@router.callback_query(F.data.startswith("plan:pay:"))
async def cb_create_stars_invoice(
    callback: CallbackQuery,
    db: DatabaseManager,
    order_service: OrderService,
    is_admin: bool = False,
) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        return

    plan_id = int(callback.data.split(":")[2])
    async with db.session() as session:
        set_repo = SettingsRepository(session)
        sales_enabled = await set_repo.get_bool("sales_enabled", True)
        maintenance = await set_repo.get_bool("maintenance_mode", False)
        if (not sales_enabled or maintenance) and not is_admin:
            await callback.answer("⛔ فروش در حال حاضر متوقف است.", show_alert=True)
            return

        plan_repo = PlanRepository(session)
        plan = await plan_repo.get_by_id(plan_id)
        if not plan or not plan.is_active:
            await callback.answer("❌ پلن انتخابی فعال نیست.", show_alert=True)
            return

        if not plan.panel_group_ids:
            await callback.answer(
                "⚠️ برای این پلن هنوز گروهی در پنل تعریف نشده است. به مدیر اطلاع دهید.",
                show_alert=True,
            )
            return

        order = await order_service.create_pending_order(
            session=session,
            telegram_user_id=callback.from_user.id,
            plan=plan,
        )
        order_public_id = order.public_order_id
        payload = order.invoice_payload
        price_stars = order.amount
        plan_name = plan.name
        plan_desc = (
            f"اشتراک {plan.name} | حجم {plan.traffic_gb} گیگابایت | مدت {plan.duration_days} روز | کد سفارش: {order_public_id}"
        )

    await callback.answer("⭐ در حال ارسال فاکتور پرداخت تلگرام...")

    await callback.message.answer_invoice(
        title=f"VIVA VPN — {plan_name}",
        description=plan_desc[:255],
        payload=payload,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=plan_name, amount=price_stars)],
    )


@router.pre_checkout_query()
async def handle_pre_checkout(
    pre_checkout_query: PreCheckoutQuery,
    db: DatabaseManager,
    payment_service: PaymentService,
) -> None:
    try:
        async with db.session() as session:
            result = await payment_service.validate_pre_checkout(
                session=session,
                telegram_user_id=pre_checkout_query.from_user.id,
                invoice_payload=pre_checkout_query.invoice_payload,
                currency=pre_checkout_query.currency,
                total_amount=pre_checkout_query.total_amount,
            )
        if result.ok:
            await pre_checkout_query.answer(ok=True)
        else:
            await pre_checkout_query.answer(
                ok=False,
                error_message=result.error_message or "خطا در اعتبارسنجی فاکتور.",
            )
    except Exception as exc:
        logger.error("Unexpected error during pre_checkout_query: %s", exc)
        await pre_checkout_query.answer(
            ok=False,
            error_message="خطای موقت در بررسی سفارش. لطفاً مجدداً تلاش کنید.",
        )


@router.message(F.successful_payment)
async def handle_successful_payment(
    message: Message,
    db: DatabaseManager,
    payment_service: PaymentService,
    subscription_service: SubscriptionService,
) -> None:
    if not message.from_user or not message.successful_payment:
        return

    sp = message.successful_payment
    async with db.session() as session:
        record = await payment_service.confirm_successful_payment(
            session=session,
            telegram_user_id=message.from_user.id,
            invoice_payload=sp.invoice_payload,
            currency=sp.currency,
            total_amount=sp.total_amount,
            telegram_payment_charge_id=sp.telegram_payment_charge_id,
        )

    if record.order_id is None:
        await message.answer(
            "⚠️ پرداخت شما دریافت شد اما سفارش متناظر یافت نشد. لطفاً با پشتیبانی تماس بگیرید."
        )
        return

    if record.already_processed and not record.should_provision:
        return

    await message.answer(
        "✅ <b>پرداخت ستاره تلگرام شما با موفقیت تأیید شد!</b>\n"
        "⚙️ در حال ساخت خودکار اشتراک شما در سرورهای VIVA...\n"
        "<i>لطفاً چند لحظه صبر کنید...</i>"
    )

    sub = await subscription_service.fulfill_paid_order(
        order_id=record.order_id,
        notify_customer=True,
    )
    if sub is None:
        await message.answer(
            "⏳ <b>پرداخت شما کاملاً محفوظ و ثبت شده است.</b>\n\n"
            "⚠️ سرور ساخت اشتراک موقتاً با تأخیر مواجه شد. سیستم بازیابی خودکار ربات "
            "هر ۴۵ ثانیه مجدداً تلاش می‌کند و لینک اشتراک شما را به محض آماده‌سازی همین‌جا ارسال خواهد کرد."
        )
