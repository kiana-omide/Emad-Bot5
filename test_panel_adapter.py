from __future__ import annotations

import json
import httpx
import pytest

from app.services.panel_client import PanelClient, PanelUserCreateRequest


@pytest.mark.asyncio
async def test_panel_adapter_pg_key_auth_and_user_creation() -> None:
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        if request.url.path == "/api/groups":
            return httpx.Response(200, json={"groups": [{"id": 3, "name": "VIP-GERMANY"}]})
        if request.url.path == "/api/user" and request.method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            assert body["data_limit"] == 30 * 1024**3
            assert body["group_ids"] == [3]
            assert body["expire"].endswith("Z")
            return httpx.Response(
                200,
                json={
                    "id": 42,
                    "username": body["username"],
                    "status": "active",
                    "data_limit": body["data_limit"],
                    "expire": body["expire"],
                    "subscription_url": "/sub/token_abc123",
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = PanelClient(
        base_url="https://emad-omid5-production.up.railway.app",
        api_key="pg_key_live_test_999",
        transport=transport,
    )

    groups = await client.list_groups()
    assert len(groups) == 1
    assert groups[0].id == 3
    assert captured_requests[0].headers["X-Api-Key"] == "pg_key_live_test_999"
    assert "Authorization" not in captured_requests[0].headers

    iso_exp, _ = client.days_to_iso_expire(30)
    created = await client.create_user(
        PanelUserCreateRequest(
            username="viva_123_test",
            data_limit=client.gb_to_bytes(30),
            expire=iso_exp,
            group_ids=[3],
            note="Order VV-12345678",
        )
    )
    sub_url = client.resolve_subscription_url(created)
    assert sub_url == "https://emad-omid5-production.up.railway.app/sub/token_abc123"
    await client.close()
