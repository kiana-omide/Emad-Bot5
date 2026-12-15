from __future__ import annotations

import pytest

from app.database.engine import DatabaseManager
from app.database.repositories import PlanRepository
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService


@pytest.mark.asyncio
async def test_pre_checkout_validation_and_payment_confirmation() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_models()

    order_service = OrderService()
    payment_service = PaymentService()

    async with db.session() as session:
        plan = await PlanRepository(session).create(
            name="VIVA PRIME",
            description="Test Plan",
            traffic_gb=30,
            duration_days=30,
            price_stars=100,
            panel_group_ids=[1],
        )
        order = await order_service.create_pending_order(
            session=session,
            telegram_user_id=555000,
            plan=plan,
        )
        payload = order.invoice_payload

    async with db.session() as session:
        bad_curr = await payment_service.validate_pre_checkout(
            session=session,
            telegram_user_id=555000,
            invoice_payload=payload,
            currency="USD",
            total_amount=100,
        )
        assert bad_curr.ok is False

    async with db.session() as session:
        valid = await payment_service.validate_pre_checkout(
            session=session,
            telegram_user_id=555000,
            invoice_payload=payload,
            currency="XTR",
            total_amount=100,
        )
        assert valid.ok is True

    async with db.session() as session:
        rec = await payment_service.confirm_successful_payment(
            session=session,
            telegram_user_id=555000,
            invoice_payload=payload,
            currency="XTR",
            total_amount=100,
            telegram_payment_charge_id="tg_charge_001",
        )
        assert rec.should_provision is True
        assert rec.already_processed is False

    await db.dispose()
