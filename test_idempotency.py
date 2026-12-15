from __future__ import annotations

import json
import httpx
import pytest

from app.database.engine import DatabaseManager
from app.database.repositories import PlanRepository
from app.services.order_service import OrderService
from app.services.panel_client import PanelClient
from app.services.payment_service import PaymentService
from app.services.subscription_service import SubscriptionService
from app.services.user_service import UserService


@pytest.mark.asyncio
async def test_duplicate_payment_never_creates_two_accounts() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_models()

    post_user_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_user_calls
        if request.method == "GET" and request.url.path.startswith("/api/user/"):
            return httpx.Response(404)
        if request.method == "POST" and request.url.path == "/api/user":
            post_user_calls += 1
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={
                    "id": 77,
                    "username": body["username"],
                    "status": "active",
                    "data_limit": body["data_limit"],
                    "subscription_url": "https://emad-omid5-production.up.railway.app/sub/unique77",
                },
            )
        return httpx.Response(404)

    panel = PanelClient(
        base_url="https://emad-omid5-production.up.railway.app",
        api_key="pg_key_test",
        transport=httpx.MockTransport(handler),
    )
    sub_service = SubscriptionService(db=db, user_service=UserService(panel), notification_service=None)
    order_service = OrderService()
    payment_service = PaymentService()

    async with db.session() as session:
        plan = await PlanRepository(session).create(
            name="VIVA GOLD",
            description=None,
            traffic_gb=50,
            duration_days=30,
            price_stars=200,
            panel_group_ids=[1],
        )
        order = await order_service.create_pending_order(session, 777111, plan)
        payload = order.invoice_payload

    async with db.session() as session:
        rec1 = await payment_service.confirm_successful_payment(
            session, 777111, payload, "XTR", 200, "charge_dup_test_1"
        )
    sub1 = await sub_service.fulfill_paid_order(rec1.order_id, notify_customer=False)  # type: ignore[arg-type]
    assert sub1 is not None

    async with db.session() as session:
        rec2 = await payment_service.confirm_successful_payment(
            session, 777111, payload, "XTR", 200, "charge_dup_test_1"
        )
    assert rec2.already_processed is True
    assert rec2.should_provision is False
    assert post_user_calls == 1

    await panel.close()
    await db.dispose()
