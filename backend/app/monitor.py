"""Background health monitor: every ECHO_INTERVAL_SECONDS, echo every registered device.

Runs as an asyncio task inside the FastAPI process. Each gRPC echo runs in a worker thread,
so slow or dead devices never block REST requests, and devices are checked in parallel.
"""
import asyncio
import logging

from . import repository as repo
from .config import Settings
from .db import connect
from .device_client import DeviceClient
from .services import DeviceService

log = logging.getLogger("controller.monitor")

ECHO_LOG_KEEP = 5000  # newest echo rows kept in the database


class HealthMonitor:
    def __init__(self, settings: Settings, client: DeviceClient):
        self.settings = settings
        self.client = client

    async def run(self) -> None:
        log.info("health monitor started: echo every %ss, timeout %ss, offline after %s failures",
                 self.settings.echo_interval_seconds, self.settings.device_timeout_seconds,
                 self.settings.offline_after_failures)
        while True:
            await self.check_all()
            await asyncio.sleep(self.settings.echo_interval_seconds)

    async def check_all(self) -> dict[int, str | None]:
        """One round: echo every device in parallel. Returns {device id: status}."""
        conn = connect(self.settings.db_path)
        try:
            device_ids = repo.list_device_ids(conn)
        finally:
            conn.close()
        if not device_ids:
            return {}
        results = await asyncio.gather(*(asyncio.to_thread(self._check_one, pk) for pk in device_ids))
        self._prune()
        statuses = dict(zip(device_ids, results))
        online = sum(1 for s in statuses.values() if s == "online")
        log.info("echo round done: %s devices, %s online", len(device_ids), online)
        return statuses

    def _prune(self) -> None:
        conn = connect(self.settings.db_path)
        try:
            with conn:
                repo.prune_echoes(conn, keep=ECHO_LOG_KEEP)
        finally:
            conn.close()

    def _check_one(self, pk: int) -> str | None:
        conn = connect(self.settings.db_path)  # one connection per thread
        try:
            return DeviceService(conn, self.client).check_health(pk, self.settings.offline_after_failures)
        except Exception:  # one bad device must not stop the monitor
            log.exception("health check for device %s failed unexpectedly", pk)
            return None
        finally:
            conn.close()
