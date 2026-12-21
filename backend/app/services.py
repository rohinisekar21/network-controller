"""Business rules. Knows nothing about HTTP; raises domain errors that main.py maps to status codes."""
import logging
import sqlite3
import time
from datetime import datetime, timezone

from . import repository as repo
from .device_client import DeviceClient, DeviceConfig, DeviceRejectedError, DeviceUnreachableError
from .schemas import ConfigUpdate, DeviceCreate, DeviceUpdate

log = logging.getLogger("controller.service")


# ---------- domain errors ----------

class DeviceNotFound(Exception):
    pass


class DuplicateDevice(Exception):
    pass


class ImmutableField(Exception):
    pass


class DeviceUnreachable(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DeviceService:
    def __init__(self, conn: sqlite3.Connection, client: DeviceClient):
        self.conn = conn
        self.client = client

    # ---------- devices ----------

    def list_devices(self) -> list[dict]:
        return repo.list_devices(self.conn)

    def get_device(self, pk: int) -> dict:
        device = repo.get_device(self.conn, pk)
        if device is None:
            raise DeviceNotFound(f"device {pk} not found")
        return device

    def onboard(self, data: DeviceCreate) -> dict:
        ip = str(data.ip)

        # Rule 1: the same IP can only be registered once (checked before contacting the device).
        if repo.find_by_ip(self.conn, ip):
            raise DuplicateDevice(f"a device with IP {ip} is already registered")

        # Ask the device who it is. Nothing is saved if it does not answer.
        try:
            info = self.client.get_device_info(ip)
        except DeviceUnreachableError as exc:
            log.warning("onboarding failed: %s unreachable (%s)", ip, exc)
            raise DeviceUnreachable(f"device at {ip} did not respond: {exc}") from exc

        # Rule 2: the same DEVICE_ID can only be registered once.
        if repo.find_by_device_id(self.conn, info.device_id):
            raise DuplicateDevice(f"device_id {info.device_id} is already registered")

        now = _now()
        try:
            with self.conn:  # one transaction: device + config row + history entry
                pk = repo.insert_device(
                    self.conn, device_id=info.device_id, ip=ip, name=data.name,
                    device_type=info.device_type, status="online", now=now,
                )
                repo.add_history(self.conn, pk, "online", "onboarded", now)
        except sqlite3.IntegrityError as exc:  # two requests raced past the checks above
            raise DuplicateDevice("device is already registered") from exc

        log.info("onboarded device %s at %s as id=%s", info.device_id, ip, pk)
        self._import_existing_config(pk, ip)
        return self.get_device(pk)

    def _import_existing_config(self, pk: int, ip: str) -> None:
        """If the device already has a configuration (kept in its own SQLite), adopt it as desired."""
        try:
            applied = self.client.get_configuration(ip)
        except (DeviceUnreachableError, DeviceRejectedError) as exc:
            log.warning("could not read existing config from %s: %s", ip, exc)
            return
        if applied.config is None:
            return
        with self.conn:
            repo.import_device_config(
                self.conn, pk, ssid=applied.config.ssid, vlan_id=applied.config.vlan_id,
                mac_address=applied.config.mac_address, version=applied.version, now=_now(),
            )
        log.info("imported existing config v%s from %s", applied.version, ip)

    def update_device(self, pk: int, data: DeviceUpdate) -> dict:
        device = self.get_device(pk)

        # Rule 3: the management IP is fixed at onboarding.
        if data.ip is not None and str(data.ip) != device["ip"]:
            raise ImmutableField("management IP cannot be changed after onboarding")

        changes = data.model_dump(exclude_unset=True, exclude={"ip"})
        with self.conn:
            repo.update_device(self.conn, pk, changes)
        return self.get_device(pk)

    def delete_device(self, pk: int) -> None:
        with self.conn:
            if not repo.delete_device(self.conn, pk):
                raise DeviceNotFound(f"device {pk} not found")
        log.info("deleted device id=%s", pk)

    # ---------- configuration ----------

    def get_config(self, pk: int) -> dict:
        """Controller copy, plus the device's live copy when it answers."""
        device = self.get_device(pk)
        result = repo.get_config(self.conn, pk)
        try:
            applied = self.client.get_configuration(device["ip"])
        except (DeviceUnreachableError, DeviceRejectedError) as exc:
            log.info("live config for device %s unavailable: %s", pk, exc)
            return {**result, "device_reachable": False, "live": None}
        live = {
            "ssid": applied.config.ssid if applied.config else None,
            "vlan_id": applied.config.vlan_id if applied.config else None,
            "mac_address": applied.config.mac_address if applied.config else None,
            "version": applied.version,
            "updated_at": applied.updated_at,
        }
        return {**result, "device_reachable": True, "live": live}

    def update_config(self, pk: int, data: ConfigUpdate) -> dict:
        """Save the desired config first (so it is never lost), then push it to the device."""
        self.get_device(pk)
        with self.conn:
            repo.save_desired_config(
                self.conn, pk, ssid=data.ssid, vlan_id=data.vlan_id,
                mac_address=data.mac_address, sync_status="out_of_sync", now=_now(),
            )
        return self.push_config(pk)

    def push_config(self, pk: int) -> dict:
        """Send the desired config to the device over gRPC and record the outcome.

        Also used to re-push automatically when an out-of-sync device answers a health echo.
        """
        device = self.get_device(pk)
        desired = repo.get_config(self.conn, pk)
        if desired["ssid"] is None:  # nothing configured yet
            return desired

        config = DeviceConfig(desired["ssid"], desired["vlan_id"], desired["mac_address"])
        version = desired["desired_version"]
        try:
            result = self.client.apply_configuration(device["ip"], config, version)
        except DeviceUnreachableError as exc:
            with self.conn:
                repo.record_push_failure(self.conn, pk, "unreachable", str(exc), _now())
            log.warning("config v%s for device %s not delivered: %s", version, pk, exc)
        except DeviceRejectedError as exc:
            with self.conn:
                repo.record_push_failure(self.conn, pk, "out_of_sync", f"rejected by device: {exc}", _now())
            log.warning("config v%s rejected by device %s: %s", version, pk, exc)
        else:
            with self.conn:
                repo.record_push_success(self.conn, pk, result.applied_version, _now())
            log.info("config v%s applied on device %s", result.applied_version, pk)
        return repo.get_config(self.conn, pk)

    # ---------- health monitoring ----------

    def check_health(self, pk: int, offline_after: int = 2) -> str | None:
        """Send one echo to one device and apply the health rules. Returns its status afterwards.

        - Reply received: reset the failure count, mark online, and re-push config if not synced.
        - No reply: count the failure; after `offline_after` failures in a row, mark offline.
        Every online/offline change is written to status_history with a timestamp.
        """
        device = repo.get_health(self.conn, pk)
        if device is None:  # deleted while the round was running
            return None
        now = _now()
        started = time.monotonic()
        try:
            replied_id = self.client.echo(device["ip"], f"health-check {now}")
        except (DeviceUnreachableError, DeviceRejectedError) as exc:
            with self.conn:
                repo.add_echo(self.conn, pk, ok=False, latency_ms=(time.monotonic() - started) * 1000,
                              detail=str(exc), sent_at=now)
                failures = repo.record_echo_failure(self.conn, pk)
                if failures >= offline_after and device["status"] != "offline":
                    repo.set_status(self.conn, pk, "offline")
                    repo.add_history(self.conn, pk, "offline",
                                     f"no echo reply {failures} times in a row: {exc}", now)
                    log.warning("device %s (%s) is now OFFLINE after %s missed echoes", pk, device["ip"], failures)
                    return "offline"
            log.info("echo to device %s (%s) failed (%s in a row): %s", pk, device["ip"], failures, exc)
            return device["status"]

        latency_ms = (time.monotonic() - started) * 1000
        with self.conn:
            repo.add_echo(self.conn, pk, ok=True, latency_ms=latency_ms,
                          detail=f"reply from {replied_id}", sent_at=now)
            repo.record_echo_success(self.conn, pk, now)
            if device["status"] != "online":
                repo.add_history(self.conn, pk, "online", "echo reply received", now)
                repo.set_status(self.conn, pk, "online")
                log.info("device %s (%s) is now ONLINE", pk, device["ip"])
        log.info("echo reply from %s (%s) in %.1f ms", replied_id, device["ip"], latency_ms)

        if repo.get_config(self.conn, pk)["sync_status"] != "synced":
            log.info("device %s answered while not synced: re-pushing desired configuration", pk)
            self.push_config(pk)
        return "online"

    # ---------- monitoring views ----------

    def history(self, pk: int) -> list[dict]:
        self.get_device(pk)
        return repo.list_history(self.conn, pk)

    def summary(self) -> dict:
        return repo.summary(self.conn)

    def echo_log(self, pk: int | None = None, limit: int = 50) -> list[dict]:
        if pk is not None:
            self.get_device(pk)
        return repo.list_echoes(self.conn, pk, limit)

    def last_echo_at(self) -> str | None:
        return repo.last_echo_at(self.conn)
