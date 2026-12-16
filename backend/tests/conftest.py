import pytest
from fastapi.testclient import TestClient

from app.device_client import DeviceInfo, DeviceUnreachableError
from app.main import app
from app.routes import get_device_client


class FakeDeviceClient:
    """Pretends a fixed set of IPs are devices; every other IP 'times out'."""

    def __init__(self):
        self.devices = {
            "172.20.0.11": DeviceInfo("device-1", "access-point"),
            "172.20.0.12": DeviceInfo("device-2", "switch"),
        }

    def get_device_info(self, ip: str) -> DeviceInfo:
        if ip not in self.devices:
            raise DeviceUnreachableError("timed out after 5s")
        return self.devices[ip]


@pytest.fixture
def fake_devices():
    return FakeDeviceClient()


@pytest.fixture
def client(tmp_path, monkeypatch, fake_devices):
    # Each test gets its own empty database file.
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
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
