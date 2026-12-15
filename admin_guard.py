from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.utils.validators import InMemoryRateLimiter


class AdminGuardMiddleware(BaseMiddleware):
    def __init__(self, admin_ids: list[int]) -> None:
        self.admin_ids = set(admin_ids)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        user_id = user.id if user else None
        is_admin = bool(user_id and user_id in self.admin_ids)
        data["is_admin"] = is_admin

        is_admin_target = False
        if isinstance(event, Message) and event.text:
            if event.text.strip().startswith("/admin"):
                is_admin_target = True
        elif isinstance(event, CallbackQuery) and event.data:
            if event.data.startswith("admin:"):
                is_admin_target = True

        if is_admin_target and not is_admin:
            if isinstance(event, CallbackQuery):
                await event.answer("⛔ دسترسی غیرمجاز! این بخش مخصوص مدیر فروشگاه است.", show_alert=True)
            elif isinstance(event, Message):
                await event.answer("⛔ شما مجوز دسترسی به پنل مدیریت را ندارید.")
            return None

        return await handler(event, data)


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self, rate_limiter: InMemoryRateLimiter, admin_ids: list[int]) -> None:
        self.limiter = rate_limiter
        self.admin_ids = set(admin_ids)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user and user.id not in self.admin_ids:
            if not self.limiter.allow(user.id):
                if isinstance(event, CallbackQuery):
                    await event.answer("⏳ لطفاً کمی آهسته‌تر درخواست ارسال کنید.", show_alert=False)
                return None
        return await handler(event, data)
