from __future__ import annotations

import re
import secrets


def generate_panel_username(telegram_user_id: int, public_order_id: str) -> str:
    clean_order = re.sub(r"[^a-z0-9]", "", public_order_id.lower())
    suffix = secrets.token_hex(2)
    raw = f"viva_{telegram_user_id}_{clean_order}_{suffix}"
    return raw[:32]
