"""How the controller talks to a device.

The service only depends on the DeviceClient interface. Session 2 adds a gRPC
implementation; until then StubDeviceClient stands in so the REST API works.
"""
from dataclasses import dataclass
from typing import Protocol


class DeviceUnreachableError(Exception):
    """The device did not answer within the timeout."""


@dataclass
class DeviceInfo:
    device_id: str
    device_type: str


class DeviceClient(Protocol):
    def get_device_info(self, ip: str) -> DeviceInfo: ...


class StubDeviceClient:
    """Temporary placeholder: pretends every IP is a device. Replaced by gRPC in Session 2."""

    def get_device_info(self, ip: str) -> DeviceInfo:
        return DeviceInfo(device_id=f"stub-{ip}", device_type="access-point")
