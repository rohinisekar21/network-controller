"""Validation tests: bad input must be rejected with 422 and a JSON error."""
import pytest

GOOD_CONFIG = {"ssid": "Office-WiFi", "vlan_id": 20, "mac_address": "aa:bb:cc:dd:ee:ff"}


def test_config_is_saved_and_versioned(onboarded):
    client, device = onboarded
    url = f"/api/devices/{device['id']}/config"

    first = client.put(url, json=GOOD_CONFIG).json()
    assert first["ssid"] == "Office-WiFi"
    assert first["mac_address"] == "AA:BB:CC:DD:EE:FF"  # normalised to upper case
    assert first["desired_version"] == 1
    assert first["sync_status"] == "out_of_sync"         # not pushed to the device yet

    second = client.put(url, json={**GOOD_CONFIG, "vlan_id": 30}).json()
    assert second["desired_version"] == 2
    assert client.get(url).json() == second


@pytest.mark.parametrize("field, bad_value", [
    ("vlan_id", 0),
    ("vlan_id", 4095),
    ("vlan_id", "ten"),
    ("ssid", ""),
    ("ssid", "x" * 33),
    ("mac_address", "AA:BB:CC:DD:EE"),
    ("mac_address", "GG:BB:CC:DD:EE:FF"),
    ("mac_address", "AABBCCDDEEFF"),
])
def test_invalid_config_returns_422(onboarded, field, bad_value):
    client, device = onboarded
    response = client.put(f"/api/devices/{device['id']}/config", json={**GOOD_CONFIG, field: bad_value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field


def test_missing_config_field_returns_422(onboarded):
    client, device = onboarded
    response = client.put(f"/api/devices/{device['id']}/config", json={"ssid": "x"})
    assert response.status_code == 422


def test_config_for_missing_device_returns_404(client):
    response = client.put("/api/devices/42/config", json=GOOD_CONFIG)
    assert response.status_code == 404


@pytest.mark.parametrize("bad_ip", ["999.1.1.1", "not-an-ip", "", "172.20.0"])
def test_onboard_invalid_ip_returns_422(client, bad_ip):
    assert client.post("/api/devices", json={"ip": bad_ip}).status_code == 422


def test_onboard_without_ip_returns_422(client):
    assert client.post("/api/devices", json={}).status_code == 422


def test_device_id_in_url_must_be_integer(client):
    assert client.get("/api/devices/abc").status_code == 422
