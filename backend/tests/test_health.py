"""Health monitoring rules (Day 8), using the fake devices."""
import asyncio
import time

from app.config import get_settings
from app.monitor import HealthMonitor

CONFIG = {"ssid": "Office", "vlan_id": 20, "mac_address": "AA:BB:CC:DD:EE:01"}


def echo_round(fake_devices):
    """Run one monitor round, exactly as the background task does every 60 s."""
    return asyncio.run(HealthMonitor(get_settings(), fake_devices).check_all())


def device_json(client, device):
    return client.get(f"/api/devices/{device['id']}").json()


def history(client, device):
    return client.get(f"/api/devices/{device['id']}/history").json()


def test_answering_device_stays_online(onboarded, fake_devices):
    client, device = onboarded
    assert echo_round(fake_devices) == {device["id"]: "online"}
    assert device_json(client, device)["status"] == "online"


def test_one_missed_echo_is_not_enough_to_go_offline(onboarded, fake_devices):
    client, device = onboarded
    fake_devices.devices["172.20.0.11"].online = False
    echo_round(fake_devices)
    assert device_json(client, device)["status"] == "online"


def test_two_missed_echoes_mark_offline_and_record_history(onboarded, fake_devices):
    client, device = onboarded
    fake_devices.devices["172.20.0.11"].online = False
    echo_round(fake_devices)
    echo_round(fake_devices)

    assert device_json(client, device)["status"] == "offline"
    latest = history(client, device)[0]
    assert latest["status"] == "offline"
    assert "2 times in a row" in latest["detail"]
    assert client.get("/api/summary").json()["offline"] == 1

    echo_round(fake_devices)  # still down: no duplicate history entry
    assert [h["status"] for h in history(client, device)] == ["offline", "online"]


def test_device_coming_back_is_marked_online(onboarded, fake_devices):
    client, device = onboarded
    fake_devices.devices["172.20.0.11"].online = False
    echo_round(fake_devices)
    echo_round(fake_devices)

    fake_devices.devices["172.20.0.11"].online = True
    echo_round(fake_devices)

    assert device_json(client, device)["status"] == "online"
    assert [h["status"] for h in history(client, device)] == ["online", "offline", "online"]
    assert history(client, device)[0]["detail"] == "echo reply received"


def test_out_of_sync_device_is_re_pushed_when_it_answers(onboarded, fake_devices):
    client, device = onboarded
    fake = fake_devices.devices["172.20.0.11"]
    fake.online = False
    pushed = client.put(f"/api/devices/{device['id']}/config", json=CONFIG).json()
    assert pushed["sync_status"] == "unreachable"
    assert fake.applied.version == 0

    fake.online = True
    echo_round(fake_devices)

    config = client.get(f"/api/devices/{device['id']}/config").json()
    assert config["sync_status"] == "synced"
    assert config["applied_version"] == 1
    assert fake.applied.config.ssid == "Office"           # it really reached the device


def test_devices_are_checked_in_parallel(client, fake_devices):
    client.post("/api/devices", json={"ip": "172.20.0.11"})
    client.post("/api/devices", json={"ip": "172.20.0.12"})
    for fake in fake_devices.devices.values():
        fake.delay = 0.5

    started = time.monotonic()
    echo_round(fake_devices)
    assert time.monotonic() - started < 0.9                # two 0.5 s echoes overlapped


def test_round_with_no_devices_is_a_no_op(client, fake_devices):
    assert echo_round(fake_devices) == {}
