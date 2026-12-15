from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Order, Plan
from app.database.repositories import OrderRepository
from app.utils.security import generate_public_order_id, generate_secure_payload


class OrderService:
    async def create_pending_order(
        self,
        session: AsyncSession,
        telegram_user_id: int,
        plan: Plan,
    ) -> Order:
        repo = OrderRepository(session)
        public_order_id = generate_public_order_id()
        invoice_payload = generate_secure_payload(prefix="viva_xtr")
        snapshot = {
            "id": plan.id,
            "name": plan.name,
            "description": plan.description or "",
            "traffic_gb": plan.traffic_gb,
            "duration_days": plan.duration_days,
            "price_stars": plan.price_stars,
            "panel_group_ids": list(plan.panel_group_ids),
        }
        return await repo.create(
            public_order_id=public_order_id,
            telegram_user_id=telegram_user_id,
            plan_id=plan.id,
            plan_snapshot=snapshot,
            amount=plan.price_stars,
            currency="XTR",
            invoice_payload=invoice_payload,
        )
