"""Configuration push and synchronisation (Day 6)."""
from app.device_client import AppliedConfig, DeviceConfig

CONFIG = {"ssid": "Office", "vlan_id": 20, "mac_address": "AA:BB:CC:DD:EE:01"}


def url(device):
    return f"/api/devices/{device['id']}/config"


def test_push_reaches_device_and_marks_synced(onboarded, fake_devices):
    client, device = onboarded
    response = client.put(url(device), json=CONFIG)

    assert response.status_code == 200
    body = response.json()
    assert body["sync_status"] == "synced"
    assert body["desired_version"] == body["applied_version"] == 1
    assert body["sync_error"] is None

    on_device = fake_devices.devices["172.20.0.11"].applied
    assert on_device.version == 1
    assert on_device.config == DeviceConfig("Office", 20, "AA:BB:CC:DD:EE:01")
    assert client.get(f"/api/devices/{device['id']}").json()["sync_status"] == "synced"


def test_unreachable_device_keeps_desired_config(onboarded, fake_devices):
    client, device = onboarded
    fake_devices.devices["172.20.0.11"].online = False

    body = client.put(url(device), json=CONFIG).json()

    assert body["sync_status"] == "unreachable"
    assert body["ssid"] == "Office"                    # desired config kept
    assert body["desired_version"] == 1
    assert body["applied_version"] == 0                # never reached the device
    assert "no response" in body["sync_error"]


def test_rejected_config_is_out_of_sync(onboarded, fake_devices):
    client, device = onboarded
    fake_devices.devices["172.20.0.11"].reject_with = "vlan not allowed"

    body = client.put(url(device), json=CONFIG).json()

    assert body["sync_status"] == "out_of_sync"
    assert "rejected by device" in body["sync_error"]


def test_next_successful_push_clears_error(onboarded, fake_devices):
    client, device = onboarded
    fake_devices.devices["172.20.0.11"].online = False
    client.put(url(device), json=CONFIG)

    fake_devices.devices["172.20.0.11"].online = True
    body = client.put(url(device), json={**CONFIG, "vlan_id": 30}).json()

    assert body["sync_status"] == "synced"
    assert body["applied_version"] == body["desired_version"] == 2
    assert body["sync_error"] is None


def test_get_config_includes_live_device_copy(onboarded):
    client, device = onboarded
    client.put(url(device), json=CONFIG)

    body = client.get(url(device)).json()

    assert body["device_reachable"] is True
    assert body["live"]["ssid"] == "Office"
    assert body["live"]["version"] == 1


def test_get_config_when_device_is_down(onboarded, fake_devices):
    client, device = onboarded
    client.put(url(device), json=CONFIG)
    fake_devices.devices["172.20.0.11"].online = False

    body = client.get(url(device)).json()

    assert body["device_reachable"] is False
    assert body["live"] is None
    assert body["ssid"] == "Office"                    # controller copy still shown


def test_onboarding_adopts_config_already_on_device(client, fake_devices):
    fake_devices.devices["172.20.0.12"].applied = AppliedConfig(
        config=DeviceConfig("Warehouse", 7, "AA:BB:CC:DD:EE:02"), version=5,
        updated_at="2026-12-17T09:00:00+00:00",
    )
    device = client.post("/api/devices", json={"ip": "172.20.0.12"}).json()

    body = client.get(url(device)).json()
    assert body["ssid"] == "Warehouse"
    assert body["desired_version"] == body["applied_version"] == 5
    assert body["sync_status"] == "synced"

    # the next change continues from the device's version
    assert client.put(url(device), json=CONFIG).json()["desired_version"] == 6
