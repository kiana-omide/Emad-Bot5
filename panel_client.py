from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.services.panel_auth import PanelAuthProvider

logger = logging.getLogger(__name__)


class PanelAPIError(Exception):
    def __init__(self, message: str, status_code: int | None = None, detail: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class PanelGroup(BaseModel):
    id: int
    name: str
    inbound_tags: list[str] = Field(default_factory=list)


class PanelUserCreateRequest(BaseModel):
    username: str
    data_limit: int
    expire: str | int
    group_ids: list[int]
    status: str = "active"
    note: str | None = None


class PanelUserResponse(BaseModel):
    id: int | None = None
    username: str
    status: str = "active"
    data_limit: int | None = None
    used_traffic: int | None = 0
    expire: str | int | None = None
    subscription_url: str | None = None
    links: list[str] = Field(default_factory=list)
    group_ids: list[int] = Field(default_factory=list)
    note: str | None = None


class PanelClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.auth = PanelAuthProvider(base_url=self.base_url, credential=api_key)
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
            transport=transport,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        headers = await self.auth.get_auth_headers(self._client)
        try:
            response = await self._client.request(
                method=method,
                url=path,
                headers=headers,
                json=json_body,
                params=params,
            )
        except httpx.RequestError as exc:
            raise PanelAPIError(f"Network error connecting to EMAD panel: {exc.__class__.__name__}") from exc

        if response.status_code in {401, 403}:
            raise PanelAPIError(
                "EMAD Panel authentication rejected (401/403). Verify EMAD_API_KEY permissions.",
                status_code=response.status_code,
            )

        if response.status_code >= 400:
            detail: Any = None
            try:
                detail = response.json()
            except Exception:
                detail = response.text[:300]
            raise PanelAPIError(
                f"EMAD Panel API returned HTTP {response.status_code} on {method} {path}",
                status_code=response.status_code,
                detail=detail,
            )

        if response.status_code == 204 or not response.content:
            return {}
        return response.json()

    async def check_connection(self) -> dict[str, Any]:
        start = time.monotonic()
        info: dict[str, Any] = {
            "ok": False,
            "base_url": self.base_url,
            "auth_mode": self.auth.mode.description,
            "latency_ms": 0,
            "groups_count": 0,
            "panel_version": "unknown",
            "error": None,
        }
        try:
            groups = await self.list_groups()
            info["groups_count"] = len(groups)
            try:
                sys_data = await self._request("GET", "/api/system")
                if isinstance(sys_data, dict):
                    info["panel_version"] = str(sys_data.get("version", "PasarGuard"))
            except PanelAPIError:
                info["panel_version"] = "PasarGuard (Authenticated)"
            info["ok"] = True
        except Exception as exc:
            info["error"] = str(exc)
        finally:
            info["latency_ms"] = int((time.monotonic() - start) * 1000)
        return info

    async def list_groups(self) -> list[PanelGroup]:
        try:
            data = await self._request("GET", "/api/groups")
        except PanelAPIError as exc:
            if exc.status_code in {403, 404}:
                data = await self._request("GET", "/api/groups/simple")
            else:
                raise

        raw_items: list[dict[str, Any]]
        if isinstance(data, list):
            raw_items = data
        elif isinstance(data, dict) and isinstance(data.get("groups"), list):
            raw_items = data["groups"]
        elif isinstance(data, dict) and isinstance(data.get("items"), list):
            raw_items = data["items"]
        else:
            raw_items = []

        groups: list[PanelGroup] = []
        for item in raw_items:
            if "id" in item and "name" in item:
                groups.append(
                    PanelGroup(
                        id=int(item["id"]),
                        name=str(item["name"]),
                        inbound_tags=list(item.get("inbound_tags") or []),
                    )
                )
        return groups

    async def get_user(self, username: str) -> PanelUserResponse | None:
        try:
            data = await self._request("GET", f"/api/user/{username}")
            return PanelUserResponse.model_validate(data)
        except PanelAPIError as exc:
            if exc.status_code == 404:
                return None
            raise

    async def create_user(self, payload: PanelUserCreateRequest) -> PanelUserResponse:
        body = payload.model_dump(exclude_none=True)
        data = await self._request("POST", "/api/user", json_body=body)
        return PanelUserResponse.model_validate(data)

    def resolve_subscription_url(self, user: PanelUserResponse) -> str:
        raw_url = (user.subscription_url or "").strip()
        if not raw_url and user.links:
            raw_url = user.links[0].strip()
        if not raw_url:
            raise PanelAPIError(
                f"Panel created user '{user.username}' without returning a subscription_url."
            )
        if raw_url.startswith("/"):
            return f"{self.base_url}{raw_url}"
        return raw_url

    @staticmethod
    def parse_expire_datetime(value: str | int | None) -> datetime | None:
        """Convert PasarGuard expiry values to an aware UTC datetime."""
        if value is None or value == "" or value == 0:
            return None
        if isinstance(value, int) or (isinstance(value, str) and value.strip().isdigit()):
            timestamp = int(value)
            # Some panel versions may expose milliseconds instead of seconds.
            if timestamp > 10_000_000_000:
                timestamp //= 1000
            try:
                return datetime.fromtimestamp(timestamp, tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                return None
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    @staticmethod
    def gb_to_bytes(traffic_gb: int) -> int:
        if traffic_gb <= 0:
            return 0
        return int(traffic_gb) * 1024 * 1024 * 1024

    @staticmethod
    def days_to_iso_expire(duration_days: int, now: datetime | None = None) -> tuple[str | int, datetime | None]:
        if duration_days <= 0:
            return 0, None
        base = now or datetime.now(timezone.utc)
        expires_dt = base + timedelta(days=int(duration_days))
        iso_str = expires_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return iso_str, expires_dt
