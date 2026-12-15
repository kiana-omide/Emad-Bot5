from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    project_name: str = Field(default="EMAD-Viva-StoreBot")
    bot_token: SecretStr = Field(..., description="Telegram Bot API token from @BotFather")
    admin_id: str = Field(..., description="Comma-separated Telegram Admin User IDs")

    emad_panel_url: str = Field(
        default="https://emad-omid5-production.up.railway.app",
        description="Base HTTPS URL of EMAD PasarGuard Panel",
    )
    emad_api_key: SecretStr = Field(
        ...,
        description="EMAD Panel API key (pg_key_...) or admin credentials",
    )

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/emad_viva_store",
        description="PostgreSQL connection string",
    )

    port: int = Field(default=8080, ge=1, le=65535)
    log_level: str = Field(default="INFO")
    timezone: str = Field(default="Asia/Tehran")

    public_bot_username: str = Field(default="viva_vpn_Ibot")
    public_channel_url: str = Field(default="https://t.me/Viva_VPN_iran")
    support_url: str = Field(default="https://t.me/Viva_VPN_iran")
    fernet_key: SecretStr | None = Field(default=None)

    panel_timeout_seconds: float = Field(default=20.0, gt=1.0)
    retry_interval_seconds: int = Field(default=45, ge=10)
    max_provision_retries: int = Field(default=15, ge=1)

    @field_validator("bot_token")
    @classmethod
    def validate_bot_token(cls, v: SecretStr) -> SecretStr:
        raw = v.get_secret_value().strip()
        if not raw or raw == "SET_IN_RAILWAY_VARIABLES" or ":" not in raw:
            raise ValueError("BOT_TOKEN must be a valid Telegram Bot API token.")
        return SecretStr(raw)

    @field_validator("emad_api_key")
    @classmethod
    def validate_emad_api_key(cls, v: SecretStr) -> SecretStr:
        raw = v.get_secret_value().strip()
        if not raw or raw == "SET_IN_RAILWAY_VARIABLES":
            raise ValueError("EMAD_API_KEY must be configured.")
        return SecretStr(raw)

    @field_validator("emad_panel_url")
    @classmethod
    def normalize_panel_url(cls, v: str) -> str:
        url = v.strip().rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise ValueError("EMAD_PANEL_URL must start with https:// or http://")
        return url

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        url = v.strip()
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://") and "+asyncpg" not in url:
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def admin_ids(self) -> List[int]:
        ids: List[int] = []
        for part in self.admin_id.split(","):
            cleaned = part.strip()
            if cleaned.isdigit():
                ids.append(int(cleaned))
        if not ids:
            raise ValueError("ADMIN_ID must contain at least one valid numeric Telegram user ID.")
        return ids


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
