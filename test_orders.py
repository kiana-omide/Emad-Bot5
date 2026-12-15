from __future__ import annotations

import json
import httpx
import pytest

from app.database.engine import DatabaseManager
from app.database.models import OrderStatus
from app.database.repositories import OrderRepository, PlanRepository
from app.services.order_service import OrderService
from app.services.panel_client import PanelClient
from app.services.payment_service import PaymentService
from app.services.subscription_service import SubscriptionService
from app.services.user_service import UserService


@pytest.mark.asyncio
async def test_failed_delivery_persists_paid_order_and_recovers() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_models()

    panel_online = False

    def handler(request: httpx.Request) -> httpx.Response:
        if not panel_online:
            return httpx.Response(503, json={"detail": "Panel restarting"})
        if request.method == "GET" and request.url.path.startswith("/api/user/"):
            return httpx.Response(404)
        if request.method == "POST" and request.url.path == "/api/user":
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={
                    "id": 91,
                    "username": body["username"],
                    "status": "active",
                    "data_limit": body["data_limit"],
                    "subscription_url": "https://emad-omid5-production.up.railway.app/sub/recovered91",
                },
            )
        return httpx.Response(404)

    panel = PanelClient(
        base_url="https://emad-omid5-production.up.railway.app",
        api_key="pg_key_test",
        transport=httpx.MockTransport(handler),
    )
    sub_service = SubscriptionService(db=db, user_service=UserService(panel), notification_service=None)

    async with db.session() as session:
        plan = await PlanRepository(session).create(
            name="VIVA ULTRA",
            description=None,
            traffic_gb=100,
            duration_days=30,
            price_stars=350,
            panel_group_ids=[2],
        )
        order = await OrderService().create_pending_order(session, 888222, plan)
        payload = order.invoice_payload

    async with db.session() as session:
        rec = await PaymentService().confirm_successful_payment(
            session, 888222, payload, "XTR", 350, "charge_outage_91"
        )

    first_try = await sub_service.fulfill_paid_order(rec.order_id, notify_customer=False)  # type: ignore[arg-type]
    assert first_try is None

    async with db.session() as session:
        stored = await OrderRepository(session).get_by_id(rec.order_id)  # type: ignore[arg-type]
        assert stored is not None
        assert stored.status == OrderStatus.DELIVERY_FAILED.value

    panel_online = True
    recovered_count = await sub_service.process_retry_queue()
    assert recovered_count == 1

    async with db.session() as session:
        final_order = await OrderRepository(session).get_by_id(rec.order_id)  # type: ignore[arg-type]
        assert final_order is not None
        assert final_order.status == OrderStatus.DELIVERED.value

    await panel.close()
    await db.dispose()
