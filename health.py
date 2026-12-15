from __future__ import annotations

import logging
from aiohttp import web

from app.database.engine import DatabaseManager

logger = logging.getLogger(__name__)


class HealthServer:
    def __init__(self, db: DatabaseManager, port: int = 8080) -> None:
        self.db = db
        self.port = port
        self._app = web.Application()
        self._app.router.add_get("/health", self.handle_health)
        self._app.router.add_get("/", self.handle_root)
        self._runner: web.AppRunner | None = None

    async def handle_root(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "service": "emad-viva-storebot"})

    async def handle_health(self, request: web.Request) -> web.Response:
        db_ok = await self.db.health_check()
        status_code = 200 if db_ok else 503
        return web.json_response(
            {
                "ok": db_ok,
                "service": "emad-viva-storebot",
            },
            status=status_code,
        )

    async def start(self) -> None:
        self._runner = web.AppRunner(self._app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, host="0.0.0.0", port=self.port)
        await site.start()
        logger.info("Health HTTP server listening on 0.0.0.0:%s", self.port)

    async def stop(self) -> None:
        if self._runner:
            await self._runner.cleanup()
