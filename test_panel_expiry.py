from datetime import datetime, timezone

from app.services.panel_client import PanelClient


def test_parse_iso_expiry_to_utc() -> None:
    value = PanelClient.parse_expire_datetime("2030-01-02T03:04:05Z")
    assert value == datetime(2030, 1, 2, 3, 4, 5, tzinfo=timezone.utc)


def test_parse_unix_expiry() -> None:
    value = PanelClient.parse_expire_datetime(1893553445)
    assert value == datetime.fromtimestamp(1893553445, tz=timezone.utc)


def test_parse_unlimited_or_missing_expiry() -> None:
    assert PanelClient.parse_expire_datetime(None) is None
    assert PanelClient.parse_expire_datetime(0) is None
