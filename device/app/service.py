"""gRPC handlers: one method per RPC in proto/device.proto."""
import logging
import re
from datetime import datetime, timezone

import grpc

import device_pb2
import device_pb2_grpc

from .config import Settings
from .storage import DeviceStore

log = logging.getLogger("device.service")

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")


def _validate(config: device_pb2.DeviceConfig, version: int) -> str | None:
    """Return an error message, or None if the configuration is valid."""
    if not 1 <= len(config.ssid) <= 32:
        return "ssid must be 1-32 characters"
    if not 1 <= config.vlan_id <= 4094:
        return "vlan_id must be between 1 and 4094"
    if not MAC_RE.match(config.mac_address.upper()):
        return "mac_address must look like AA:BB:CC:DD:EE:FF"
    if version < 1:
        return "version must be 1 or higher"
    return None


class DeviceService(device_pb2_grpc.DeviceServiceServicer):
    def __init__(self, settings: Settings, store: DeviceStore):
        self.settings = settings
        self.store = store

    def GetDeviceInfo(self, request, context):
        log.info("GetDeviceInfo from %s", context.peer())
        return device_pb2.DeviceInfo(
            device_id=self.settings.device_id,
            device_type=self.settings.device_type,
            firmware_version=self.settings.firmware_version,
        )

    def ApplyConfiguration(self, request, context):
        error = _validate(request.config, request.version)
        if error:
            log.warning("rejected configuration v%s: %s", request.version, error)
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, error)

        saved = self.store.apply_config(
            ssid=request.config.ssid,
            vlan_id=request.config.vlan_id,
            mac_address=request.config.mac_address.upper(),
            version=request.version,
        )
        log.info("applied configuration v%s ssid=%s vlan=%s",
                 saved["version"], saved["ssid"], saved["vlan_id"])
        return device_pb2.ApplyConfigurationResponse(
            success=True, applied_version=saved["version"], updated_at=saved["updated_at"],
        )

    def GetConfiguration(self, request, context):
        saved = self.store.get_config()
        return device_pb2.GetConfigurationResponse(
            config=device_pb2.DeviceConfig(
                ssid=saved["ssid"] or "",
                vlan_id=saved["vlan_id"] or 0,
                mac_address=saved["mac_address"] or "",
            ),
            version=saved["version"],
            updated_at=saved["updated_at"] or "",
        )

    def Echo(self, request, context):
        log.info("Echo from %s: %s", context.peer(), request.message)
        return device_pb2.EchoResponse(
            message=request.message,
            device_id=self.settings.device_id,
            received_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
