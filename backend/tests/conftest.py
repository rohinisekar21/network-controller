import sys
import tempfile
import time
from pathlib import Path

import pytest
from grpc_tools import protoc

# Generate the gRPC code from the shared .proto into a temp folder, like the Docker build does.
PROTO_DIR = Path(__file__).resolve().parents[2] / "proto"
GENERATED = tempfile.mkdtemp(prefix="controller-stubs-")
if protoc.main(["protoc", f"-I{PROTO_DIR}", f"--python_out={GENERATED}",
                f"--grpc_python_out={GENERATED}", str(PROTO_DIR / "device.proto")]) != 0:
    raise RuntimeError("could not generate gRPC code from device.proto")
sys.path.insert(0, GENERATED)

from fastapi.testclient import TestClient  # noqa: E402

from app.device_client import (AppliedConfig, ApplyResult, DeviceConfig,  # noqa: E402
                               DeviceInfo, DeviceRejectedError, DeviceUnreachableError)
from app.main import app  # noqa: E402
from app.routes import get_device_client  # noqa: E402


class FakeDevice:
    def __init__(self, device_id: str, device_type: str):
        self.info = DeviceInfo(device_id, device_type)
        self.applied = AppliedConfig(config=None, version=0, updated_at=None)
        self.online = True
        self.reject_with = None  # set to a message to make the device refuse configuration
        self.delay = 0.0         # seconds to wait before answering an echo


class FakeDeviceClient:
    """Pretends a fixed set of IPs are devices; any other IP, or one set offline, 'times out'."""

    def __init__(self):
        self.devices = {
            "172.20.0.11": FakeDevice("device-1", "access-point"),
            "172.20.0.12": FakeDevice("device-2", "switch"),
        }
        self.apply_calls = []

    def _device(self, ip: str) -> FakeDevice:
        device = self.devices.get(ip)
        if device is None or not device.online:
            raise DeviceUnreachableError("no response within 5s")
        return device

    def get_device_info(self, ip):
        return self._device(ip).info

    def apply_configuration(self, ip, config: DeviceConfig, version):
        device = self._device(ip)
        if device.reject_with:
            raise DeviceRejectedError(device.reject_with)
        self.apply_calls.append((ip, version))
        device.applied = AppliedConfig(config=config, version=version, updated_at="2026-12-17T10:00:00+00:00")
        return ApplyResult(applied_version=version, updated_at=device.applied.updated_at)

    def get_configuration(self, ip):
        return self._device(ip).applied

    def echo(self, ip, message):
        device = self._device(ip)
        time.sleep(device.delay)
        return device.info.device_id


@pytest.fixture
def fake_devices():
    return FakeDeviceClient()


@pytest.fixture
def client(tmp_path, monkeypatch, fake_devices):
    # Each test gets its own empty database file.
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MONITOR_ENABLED", "false")  # tests run health checks themselves
    app.dependency_overrides[get_device_client] = lambda: fake_devices
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def onboarded(client):
    """A client with one device already onboarded; returns (client, device JSON)."""
    response = client.post("/api/devices", json={"ip": "172.20.0.11", "name": "lobby-ap"})
    assert response.status_code == 201
    return client, response.json()
