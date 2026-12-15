from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Order, OrderStatus, utc_now
from app.database.repositories import OrderRepository

logger = logging.getLogger(__name__)


@dataclass
class PreCheckoutValidationResult:
    ok: bool
    error_message: str | None = None


@dataclass
class PaymentRecordResult:
    order_id: int | None
    should_provision: bool
    already_processed: bool


class PaymentService:
    async def validate_pre_checkout(
        self,
        session: AsyncSession,
        telegram_user_id: int,
        invoice_payload: str,
        currency: str,
        total_amount: int,
    ) -> PreCheckoutValidationResult:
        if currency != "XTR":
            return PreCheckoutValidationResult(
                ok=False,
                error_message="واحد پول نامعتبر است. پرداخت فقط با ستاره تلگرام (XTR) مجاز است.",
            )

        repo = OrderRepository(session)
        order = await repo.get_by_payload(invoice_payload)
        if not order:
            return PreCheckoutValidationResult(
                ok=False,
                error_message="سفارش مورد نظر یافت نشد یا منقضی شده است.",
            )

        if order.telegram_user_id != telegram_user_id:
            return PreCheckoutValidationResult(
                ok=False,
                error_message="عدم تطابق شناسه کاربری با صادرکننده فاکتور.",
            )

        if order.status != OrderStatus.PENDING.value:
            return PreCheckoutValidationResult(
                ok=False,
                error_message="این فاکتور قبلاً پردازش یا لغو شده است.",
            )

        if order.amount != total_amount:
            return PreCheckoutValidationResult(
                ok=False,
                error_message="مبلغ پرداختی با مبلغ فاکتور مطابقت ندارد.",
            )

        return PreCheckoutValidationResult(ok=True)

    async def confirm_successful_payment(
        self,
        session: AsyncSession,
        telegram_user_id: int,
        invoice_payload: str,
        currency: str,
        total_amount: int,
        telegram_payment_charge_id: str,
    ) -> PaymentRecordResult:
        repo = OrderRepository(session)

        if await repo.payment_event_exists(telegram_payment_charge_id):
            logger.info("Duplicate Telegram payment event ignored.")
            existing = await repo.get_by_payload(invoice_payload)
            return PaymentRecordResult(
                order_id=existing.id if existing else None,
                should_provision=False,
                already_processed=True,
            )

        order: Order | None = await repo.get_by_payload(invoice_payload, for_update=True)
        if not order:
            return PaymentRecordResult(
                order_id=None,
                should_provision=False,
                already_processed=False,
            )

        if order.telegram_user_id != telegram_user_id or currency != "XTR" or order.amount != total_amount:
            return PaymentRecordResult(
                order_id=order.id,
                should_provision=False,
                already_processed=False,
            )

        if order.status in {
            OrderStatus.PAYMENT_CONFIRMED.value,
            OrderStatus.PROCESSING.value,
            OrderStatus.DELIVERED.value,
            OrderStatus.DELIVERY_FAILED.value,
        }:
            return PaymentRecordResult(
                order_id=order.id,
                should_provision=order.status != OrderStatus.DELIVERED.value,
                already_processed=True,
            )

        try:
            await repo.record_payment_event(
                charge_id=telegram_payment_charge_id,
                order_id=order.id,
                event_type="successful_payment",
            )
        except IntegrityError:
            await session.rollback()
            return PaymentRecordResult(
                order_id=order.id,
                should_provision=False,
                already_processed=True,
            )

        order.telegram_payment_charge_id = telegram_payment_charge_id
        order.status = OrderStatus.PAYMENT_CONFIRMED.value
        order.paid_at = utc_now()
        await session.flush()

        return PaymentRecordResult(
            order_id=order.id,
            should_provision=True,
            already_processed=False,
        )
