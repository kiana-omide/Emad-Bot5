from __future__ import annotations

import logging
import pytest
from pydantic import ValidationError

from app.config.logging import SecretRedactingFilter
from app.config.settings import Settings


def test_settings_valid_configuration() -> None:
    s = Settings(
        BOT_TOKEN="123456789:ABCdefGHIjklMNOpqrsTUVwxyz1234567890",
        ADMIN_ID="111111, 222222",
        EMAD_PANEL_URL="https://emad-omid5-production.up.railway.app/",
        EMAD_API_KEY="pg_key_test_secret_123456789",
        DATABASE_URL="postgres://user:pass@host:5432/dbname",
    )
    assert s.admin_ids == [111111, 222222]
    assert s.emad_panel_url == "https://emad-omid5-production.up.railway.app"
    assert s.database_url == "postgresql+asyncpg://user:pass@host:5432/dbname"


def test_settings_rejects_placeholder_secrets() -> None:
    with pytest.raises(ValidationError):
        Settings(
            BOT_TOKEN="SET_IN_RAILWAY_VARIABLES",
            ADMIN_ID="111111",
            EMAD_API_KEY="pg_key_valid",
        )


def test_secret_redacting_filter() -> None:
    flt = SecretRedactingFilter(extra_secrets=["my_super_secret_key"])
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=1,
        msg="Token 987654321:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPPQQ11 and pg_key_abcdef12345 and https://panel.example.com/sub/xyz987",
        args=(),
        exc_info=None,
    )
    flt.filter(rec)
    assert "987654321:" not in rec.msg
    assert "pg_key_abcdef12345" not in rec.msg
    assert "/sub/xyz987" not in rec.msg
    assert "[REDACTED_BOT_TOKEN]" in rec.msg
    assert "[REDACTED_PG_KEY]" in rec.msg
    assert "[REDACTED_SUB_URL]" in rec.msg
