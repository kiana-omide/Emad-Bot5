from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import jdatetime

TEHRAN_TZ = ZoneInfo("Asia/Tehran")

ORDER_STATUS_FA: dict[str, str] = {
    "pending": "⏳ در انتظار پرداخت",
    "payment_confirmed": "✅ پرداخت تأیید شد",
    "processing": "⚙️ در حال ساخت اشتراک",
    "delivered": "🎉 تحویل داده شده",
    "delivery_failed": "⚠️ خطا در تحویل (در صف پیگیری خودکار)",
    "cancelled": "❌ لغو شده",
    "refunded": "↩️ بازگشت وجه",
}


def format_tehran_jalali(dt: datetime | None) -> str:
    if dt is None:
        return "نامحدود"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local_dt = dt.astimezone(TEHRAN_TZ)
    jdt = jdatetime.datetime.fromgregorian(datetime=local_dt)
    return jdt.strftime("%Y/%m/%d - %H:%M")


def format_traffic_gb(traffic_gb: int) -> str:
    if traffic_gb <= 0:
        return "نامحدود"
    return f"{traffic_gb} گیگابایت"


def format_duration_days(days: int) -> str:
    if days <= 0:
        return "نامحدود"
    return f"{days} روز"


def format_stars(stars: int) -> str:
    return f"{stars:,} ستاره تلگرام (Stars)"


def translate_order_status(status: str) -> str:
    return ORDER_STATUS_FA.get(status, status)


def escape_html(text: str | None) -> str:
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
