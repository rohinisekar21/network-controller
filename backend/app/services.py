"""Business rules. Knows nothing about HTTP; raises domain errors that main.py maps to status codes."""
import logging
import sqlite3
from datetime import datetime, timezone

from . import repository as repo
from .device_client import DeviceClient, DeviceUnreachableError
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
        return self.get_device(pk)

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
        self.get_device(pk)
        return repo.get_config(self.conn, pk)

    def update_config(self, pk: int, data: ConfigUpdate) -> dict:
        self.get_device(pk)
        # Desired config is saved first. Pushing it to the device over gRPC arrives in
        # Session 3; until it is acknowledged the device is out of sync.
        with self.conn:
            repo.save_desired_config(
                self.conn, pk, ssid=data.ssid, vlan_id=data.vlan_id,
                mac_address=data.mac_address, sync_status="out_of_sync", now=_now(),
            )
        return repo.get_config(self.conn, pk)

    # ---------- monitoring ----------

    def history(self, pk: int) -> list[dict]:
        self.get_device(pk)
        return repo.list_history(self.conn, pk)

    def summary(self) -> dict:
        return repo.summary(self.conn)
