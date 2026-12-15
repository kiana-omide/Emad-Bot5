from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.types import CallbackQuery, Message

from app.bot.middlewares.admin_guard import AdminGuardMiddleware


@pytest.mark.asyncio
async def test_admin_guard_blocks_unauthorized_user() -> None:
    middleware = AdminGuardMiddleware(admin_ids=[1001, 1002])
    handler = AsyncMock()

    fake_msg = SimpleNamespace(
        from_user=SimpleNamespace(id=9999),
        text="/admin",
        answer=AsyncMock(),
    )
    fake_msg.__class__ = Message  # type: ignore[assignment]

    result = await middleware(handler, fake_msg, {})
    assert result is None
    handler.assert_not_awaited()
    fake_msg.answer.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_guard_allows_authorized_admin() -> None:
    middleware = AdminGuardMiddleware(admin_ids=[1001, 1002])
    handler = AsyncMock(return_value="OK")

    fake_cb = SimpleNamespace(
        from_user=SimpleNamespace(id=1002),
        data="admin:dashboard",
        answer=AsyncMock(),
    )
    fake_cb.__class__ = CallbackQuery  # type: ignore[assignment]

    data: dict = {}
    result = await middleware(handler, fake_cb, data)
    assert result == "OK"
    assert data["is_admin"] is True
    handler.assert_awaited_once()
