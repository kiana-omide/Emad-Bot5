from __future__ import annotations

import time
from collections import defaultdict
from urllib.parse import urlparse


def is_valid_https_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def parse_positive_int(text: str, min_val: int = 1, max_val: int = 1_000_000) -> int | None:
    cleaned = text.strip()
    persian_digits = "۰۱۲۳۴۵۶۷۸۹"
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    for idx, ch in enumerate(persian_digits):
        cleaned = cleaned.replace(ch, str(idx))
    for idx, ch in enumerate(arabic_digits):
        cleaned = cleaned.replace(ch, str(idx))
    if not cleaned.isdigit():
        return None
    val = int(cleaned)
    if min_val <= val <= max_val:
        return val
    return None


class InMemoryRateLimiter:
    def __init__(self, max_events: int = 12, window_seconds: float = 10.0) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: dict[int, list[float]] = defaultdict(list)

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        timestamps = [t for t in self._events[user_id] if t > cutoff]
        if len(timestamps) >= self.max_events:
            self._events[user_id] = timestamps
            return False
        timestamps.append(now)
        self._events[user_id] = timestamps
        return True
