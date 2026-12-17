"""CRUD tests for /api/devices."""


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_list_starts_empty(client):
    assert client.get("/api/devices").json() == []


def test_onboard_stores_device_info(onboarded):
    client, device = onboarded
    assert device["device_id"] == "device-1"
    assert device["ip"] == "172.20.0.11"
    assert device["status"] == "online"
    assert client.get(f"/api/devices/{device['id']}").json() == device
    assert len(client.get("/api/devices").json()) == 1


def test_duplicate_ip_returns_409(onboarded):
    client, _ = onboarded
    response = client.post("/api/devices", json={"ip": "172.20.0.11"})
    assert response.status_code == 409
    assert "already registered" in response.json()["detail"]


def test_duplicate_device_id_returns_409(onboarded, fake_devices):
    client, _ = onboarded
    # A different IP that reports the same DEVICE_ID
    fake_devices.devices["172.20.0.99"] = fake_devices.devices["172.20.0.11"]
    response = client.post("/api/devices", json={"ip": "172.20.0.99"})
    assert response.status_code == 409


def test_unreachable_ip_returns_504_and_saves_nothing(client):
    response = client.post("/api/devices", json={"ip": "172.20.0.250"})
    assert response.status_code == 504
    assert "did not respond" in response.json()["detail"]
    assert client.get("/api/devices").json() == []


def test_get_missing_device_returns_404(client):
    response = client.get("/api/devices/42")
    assert response.status_code == 404
    assert response.json() == {"detail": "device 42 not found"}


def test_update_editable_fields(onboarded):
    client, device = onboarded
    response = client.put(f"/api/devices/{device['id']}",
                          json={"name": "hall-ap", "location": "Floor 2"})
    assert response.status_code == 200
    assert response.json()["name"] == "hall-ap"
    assert response.json()["location"] == "Floor 2"


def test_changing_management_ip_is_rejected(onboarded):
    client, device = onboarded
    response = client.put(f"/api/devices/{device['id']}", json={"ip": "172.20.0.50"})
    assert response.status_code == 400
    assert "cannot be changed" in response.json()["detail"]
    assert client.get(f"/api/devices/{device['id']}").json()["ip"] == "172.20.0.11"


def test_sending_same_ip_in_update_is_allowed(onboarded):
    client, device = onboarded
    response = client.put(f"/api/devices/{device['id']}", json={"ip": "172.20.0.11", "name": "x"})
    assert response.status_code == 200


def test_delete_device(onboarded):
    client, device = onboarded
    assert client.delete(f"/api/devices/{device['id']}").status_code == 204
    assert client.get(f"/api/devices/{device['id']}").status_code == 404
    assert client.delete(f"/api/devices/{device['id']}").status_code == 404


def test_history_records_onboarding(onboarded):
    client, device = onboarded
    history = client.get(f"/api/devices/{device['id']}/history").json()
    assert history[0]["status"] == "online"
    assert history[0]["detail"] == "onboarded"


def test_summary_counts(onboarded, fake_devices):
    client, device = onboarded
    client.post("/api/devices", json={"ip": "172.20.0.12"})
    fake_devices.devices["172.20.0.11"].online = False  # push fails, so device 1 is not synced
    client.put(f"/api/devices/{device['id']}/config",
               json={"ssid": "Lab", "vlan_id": 10, "mac_address": "AA:BB:CC:DD:EE:01"})
    assert client.get("/api/summary").json() == {
        "total": 2, "online": 2, "offline": 0, "unknown": 0, "out_of_sync": 1,
    }
