from __future__ import annotations

import logging
import re
import sys
from typing import Iterable


class SecretRedactingFilter(logging.Filter):
    PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
        (re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,50}\b"), "[REDACTED_BOT_TOKEN]"),
        (re.compile(r"\bpg_key_[A-Za-z0-9_-]+\b"), "[REDACTED_PG_KEY]"),
        (re.compile(r"(?i)(X-Api-Key|Authorization)\s*[:=]\s*['\"]?[^\s'\"]+"), r"\1=[REDACTED]"),
        (re.compile(r"https?://[^\s]+/sub/[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=-]+"), "[REDACTED_SUB_URL]"),
    )

    def __init__(self, extra_secrets: Iterable[str] | None = None) -> None:
        super().__init__()
        self._literals = [s for s in (extra_secrets or []) if s and len(s) >= 6]

    def _scrub(self, text: str) -> str:
        result = text
        for secret in self._literals:
            if secret in result:
                result = result.replace(secret, "[REDACTED]")
        for pattern, replacement in self.PATTERNS:
            result = pattern.sub(replacement, result)
        return result

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._scrub(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: self._scrub(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    self._scrub(a) if isinstance(a, str) else a for a in record.args
                )
        return True


def setup_logging(level: str = "INFO", extra_secrets: Iterable[str] | None = None) -> None:
    log_level = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(log_level)

    for handler in list(root.handlers):
        root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    handler.addFilter(SecretRedactingFilter(extra_secrets=extra_secrets))
    root.addHandler(handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("aiogram.event").setLevel(logging.INFO)
