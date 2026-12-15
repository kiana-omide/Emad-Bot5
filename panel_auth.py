from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)


class PanelAuthError(Exception):
    pass


@dataclass
class AuthMode:
    kind: str
    header_name: str
    description: str


class PanelAuthProvider:
    def __init__(self, base_url: str, credential: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.credential = credential.strip()
        self._cached_jwt: str | None = None
        self._jwt_expires_at: float = 0.0

        if self.credential.startswith("pg_key_"):
            self.mode = AuthMode(
                kind="pg_api_key",
                header_name="X-Api-Key",
                description="PasarGuard API Key (X-Api-Key: pg_key_...)",
            )
        elif ":" in self.credential and not self.credential.startswith("eyJ"):
            self.mode = AuthMode(
                kind="bearer_jwt",
                header_name="Authorization",
                description="PasarGuard Admin OAuth2 Password Token (/api/admin/token)",
            )
        else:
            self.mode = AuthMode(
                kind="pg_api_key",
                header_name="X-Api-Key",
                description="Custom API Key Header (X-Api-Key)",
            )

    async def get_auth_headers(self, client: httpx.AsyncClient) -> dict[str, str]:
        if self.mode.kind == "pg_api_key":
            return {
                "X-Api-Key": self.credential,
                "Accept": "application/json",
            }

        now = time.monotonic()
        if self._cached_jwt and now < self._jwt_expires_at:
            return {
                "Authorization": f"Bearer {self._cached_jwt}",
                "Accept": "application/json",
            }

        username, password = self.credential.split(":", 1)
        resp = await client.post(
            f"{self.base_url}/api/admin/token",
            data={"username": username, "password": password},
            headers={"Accept": "application/json"},
        )
        if resp.status_code != 200:
            raise PanelAuthError(
                f"Failed to obtain admin token from /api/admin/token (HTTP {resp.status_code})."
            )
        payload = resp.json()
        token = payload.get("access_token")
        if not token:
            raise PanelAuthError("Panel token response missing 'access_token'.")
        self._cached_jwt = token
        self._jwt_expires_at = now + 3300.0
        return {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
