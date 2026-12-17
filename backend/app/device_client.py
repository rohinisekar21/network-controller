"""How the controller talks to a device: the interface the service depends on.

The real implementation is GrpcDeviceClient (grpc_client.py). Tests swap in a fake.
"""
from dataclasses import dataclass
from typing import Optional, Protocol


class DeviceUnreachableError(Exception):
    """The device did not answer (timeout, connection refused, ...)."""


class DeviceRejectedError(Exception):
    """The device answered but refused the request (e.g. invalid configuration)."""


@dataclass
class DeviceInfo:
    device_id: str
    device_type: str
    firmware_version: str = ""


@dataclass
class DeviceConfig:
    ssid: str
    vlan_id: int
    mac_address: str


@dataclass
class AppliedConfig:
    config: Optional[DeviceConfig]   # None if the device has never been configured
    version: int
    updated_at: Optional[str]


@dataclass
class ApplyResult:
    applied_version: int
    updated_at: str


class DeviceClient(Protocol):
    def get_device_info(self, ip: str) -> DeviceInfo: ...

    def apply_configuration(self, ip: str, config: DeviceConfig, version: int) -> ApplyResult: ...

    def get_configuration(self, ip: str) -> AppliedConfig: ...

    def echo(self, ip: str, message: str) -> str: ...
