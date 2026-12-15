from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Sequence

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database.models import (
    Administrator,
    Customer,
    Order,
    OrderStatus,
    PaymentEvent,
    Plan,
    Setting,
    Subscription,
    utc_now,
)


class SettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, key: str, default: str = "") -> str:
        stmt = select(Setting).where(Setting.key == key)
        res = await self.session.execute(stmt)
        item = res.scalar_one_or_none()
        return item.value if item else default

    async def set(self, key: str, value: str) -> None:
        stmt = select(Setting).where(Setting.key == key)
        res = await self.session.execute(stmt)
        item = res.scalar_one_or_none()
        if item:
            item.value = value
            item.updated_at = utc_now()
        else:
            self.session.add(Setting(key=key, value=value))
        await self.session.flush()

    async def get_bool(self, key: str, default: bool = True) -> bool:
        val = await self.get(key, "true" if default else "false")
        return val.strip().lower() in {"1", "true", "yes", "on"}

    async def get_json(self, key: str, default: Any = None) -> Any:
        raw = await self.get(key, "")
        if not raw:
            return default
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return default

    async def set_json(self, key: str, value: Any) -> None:
        await self.set(key, json.dumps(value, ensure_ascii=False))


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def sync_env_admins(self, admin_ids: list[int]) -> None:
        for tid in admin_ids:
            stmt = select(Administrator).where(Administrator.telegram_id == tid)
            res = await self.session.execute(stmt)
            if res.scalar_one_or_none() is None:
                self.session.add(Administrator(telegram_id=tid, role="owner"))
        await self.session.flush()

    async def is_admin(self, telegram_id: int) -> bool:
        stmt = select(Administrator.id).where(Administrator.telegram_id == telegram_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none() is not None


class CustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert(
        self, telegram_id: int, username: str | None, first_name: str | None
    ) -> Customer:
        stmt = select(Customer).where(Customer.telegram_id == telegram_id)
        res = await self.session.execute(stmt)
        customer = res.scalar_one_or_none()
        if customer:
            customer.username = username
            customer.first_name = first_name
            customer.updated_at = utc_now()
        else:
            customer = Customer(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
            )
            self.session.add(customer)
        await self.session.flush()
        return customer

    async def get_by_telegram_id(self, telegram_id: int) -> Customer | None:
        stmt = select(Customer).where(Customer.telegram_id == telegram_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()


class PlanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_active(self) -> Sequence[Plan]:
        stmt = select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.price_stars.asc(), Plan.id.asc())
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def list_all(self) -> Sequence[Plan]:
        stmt = select(Plan).order_by(Plan.id.asc())
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def get_by_id(self, plan_id: int) -> Plan | None:
        stmt = select(Plan).where(Plan.id == plan_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def create(
        self,
        name: str,
        description: str | None,
        traffic_gb: int,
        duration_days: int,
        price_stars: int,
        panel_group_ids: list[int],
        is_active: bool = True,
    ) -> Plan:
        plan = Plan(
            name=name,
            description=description,
            traffic_gb=traffic_gb,
            duration_days=duration_days,
            price_stars=price_stars,
            panel_group_ids=panel_group_ids,
            is_active=is_active,
        )
        self.session.add(plan)
        await self.session.flush()
        return plan

    async def delete(self, plan_id: int) -> bool:
        plan = await self.get_by_id(plan_id)
        if not plan:
            return False
        await self.session.delete(plan)
        await self.session.flush()
        return True


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        public_order_id: str,
        telegram_user_id: int,
        plan_id: int,
        plan_snapshot: dict[str, Any],
        amount: int,
        currency: str,
        invoice_payload: str,
    ) -> Order:
        order = Order(
            public_order_id=public_order_id,
            telegram_user_id=telegram_user_id,
            plan_id=plan_id,
            plan_snapshot=plan_snapshot,
            amount=amount,
            currency=currency,
            invoice_payload=invoice_payload,
            status=OrderStatus.PENDING.value,
        )
        self.session.add(order)
        await self.session.flush()
        return order

    async def get_by_payload(self, payload: str, for_update: bool = False) -> Order | None:
        stmt = (
            select(Order)
            .options(selectinload(Order.subscription))
            .where(Order.invoice_payload == payload)
        )
        if for_update:
            stmt = stmt.with_for_update()
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_public_id(self, public_order_id: str) -> Order | None:
        stmt = (
            select(Order)
            .options(selectinload(Order.subscription))
            .where(Order.public_order_id == public_order_id.upper())
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_id(self, order_id: int, for_update: bool = False) -> Order | None:
        stmt = (
            select(Order)
            .options(selectinload(Order.subscription))
            .where(Order.id == order_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_by_user(self, telegram_user_id: int, limit: int = 15) -> Sequence[Order]:
        stmt = (
            select(Order)
            .options(selectinload(Order.subscription))
            .where(Order.telegram_user_id == telegram_user_id)
            .order_by(desc(Order.created_at))
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def list_recent(self, limit: int = 20) -> Sequence[Order]:
        stmt = (
            select(Order)
            .options(selectinload(Order.subscription))
            .order_by(desc(Order.created_at))
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def list_retryable_orders(self, max_retries: int = 15) -> Sequence[Order]:
        stmt = (
            select(Order)
            .options(selectinload(Order.subscription))
            .where(
                Order.status.in_(
                    [
                        OrderStatus.PAYMENT_CONFIRMED.value,
                        OrderStatus.DELIVERY_FAILED.value,
                    ]
                ),
                Order.retry_count < max_retries,
            )
            .order_by(Order.paid_at.asc())
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def payment_event_exists(self, charge_id: str) -> bool:
        stmt = select(PaymentEvent.id).where(PaymentEvent.telegram_payment_charge_id == charge_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none() is not None

    async def record_payment_event(
        self, charge_id: str, order_id: int, event_type: str = "successful_payment"
    ) -> PaymentEvent:
        event = PaymentEvent(
            telegram_payment_charge_id=charge_id,
            order_id=order_id,
            event_type=event_type,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def sales_summary(self) -> dict[str, int]:
        total_orders_stmt = select(func.count(Order.id))
        delivered_stmt = select(func.count(Order.id)).where(
            Order.status == OrderStatus.DELIVERED.value
        )
        failed_stmt = select(func.count(Order.id)).where(
            Order.status.in_(
                [OrderStatus.DELIVERY_FAILED.value, OrderStatus.PAYMENT_CONFIRMED.value]
            )
        )
        revenue_stmt = select(func.coalesce(func.sum(Order.amount), 0)).where(
            Order.status.in_(
                [
                    OrderStatus.PAYMENT_CONFIRMED.value,
                    OrderStatus.PROCESSING.value,
                    OrderStatus.DELIVERED.value,
                    OrderStatus.DELIVERY_FAILED.value,
                ]
            )
        )
        total_orders = (await self.session.execute(total_orders_stmt)).scalar_one()
        delivered_orders = (await self.session.execute(delivered_stmt)).scalar_one()
        pending_delivery = (await self.session.execute(failed_stmt)).scalar_one()
        total_stars = (await self.session.execute(revenue_stmt)).scalar_one()
        return {
            "total_orders": int(total_orders or 0),
            "delivered_orders": int(delivered_orders or 0),
            "pending_delivery": int(pending_delivery or 0),
            "total_stars": int(total_stars or 0),
        }


class SubscriptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        order_id: int,
        telegram_user_id: int,
        panel_username: str,
        panel_user_id: int | None,
        subscription_url: str,
        traffic_limit: int,
        expires_at: datetime | None,
        status: str = "active",
    ) -> Subscription:
        sub = Subscription(
            order_id=order_id,
            telegram_user_id=telegram_user_id,
            panel_username=panel_username,
            panel_user_id=panel_user_id,
            subscription_url=subscription_url,
            traffic_limit=traffic_limit,
            expires_at=expires_at,
            status=status,
        )
        self.session.add(sub)
        await self.session.flush()
        return sub

    async def list_by_user(self, telegram_user_id: int) -> Sequence[Subscription]:
        stmt = (
            select(Subscription)
            .options(selectinload(Subscription.order))
            .where(Subscription.telegram_user_id == telegram_user_id)
            .order_by(desc(Subscription.created_at))
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def get_by_id_for_user(
        self, subscription_id: int, telegram_user_id: int
    ) -> Subscription | None:
        stmt = (
            select(Subscription)
            .options(selectinload(Subscription.order))
            .where(
                Subscription.id == subscription_id,
                Subscription.telegram_user_id == telegram_user_id,
            )
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()
