"""Echo log: every health-check echo is recorded and readable through the REST API."""
import asyncio

from app import repository as repo
from app.config import get_settings
from app.db import connect
from app.monitor import HealthMonitor


def echo_round(fake_devices):
    return asyncio.run(HealthMonitor(get_settings(), fake_devices).check_all())


def test_every_echo_is_logged_newest_first(onboarded, fake_devices):
    client, device = onboarded
    echo_round(fake_devices)
    fake_devices.devices["172.20.0.11"].online = False
    echo_round(fake_devices)

    log = client.get("/api/echo-log").json()
    assert len(log) == 2
    newest, oldest = log
    assert newest["ok"] is False
    assert "no response" in newest["detail"]
    assert oldest["ok"] is True
    assert oldest["detail"] == "reply from device-1"
    assert oldest["latency_ms"] >= 0
    assert oldest["device_id"] == "device-1" and oldest["ip"] == "172.20.0.11"


def test_echo_log_for_one_device(client, fake_devices):
    first = client.post("/api/devices", json={"ip": "172.20.0.11"}).json()
    client.post("/api/devices", json={"ip": "172.20.0.12"})
    echo_round(fake_devices)

    assert len(client.get("/api/echo-log").json()) == 2
    only_first = client.get(f"/api/echo-log?device_id={first['id']}").json()
    assert [e["device_id"] for e in only_first] == ["device-1"]
    assert client.get("/api/echo-log?device_id=99").status_code == 404


def test_echo_log_limit_is_validated(client):
    assert client.get("/api/echo-log?limit=0").status_code == 422
    assert client.get("/api/echo-log?limit=501").status_code == 422


def test_monitor_info(onboarded, fake_devices):
    client, _ = onboarded
    info = client.get("/api/monitor").json()
    assert info["echo_interval_seconds"] == 60
    assert info["offline_after_failures"] == 2
    assert info["last_round_at"] is None

    echo_round(fake_devices)
    assert client.get("/api/monitor").json()["last_round_at"] is not None


def test_old_echoes_are_pruned(onboarded):
    client, device = onboarded
    conn = connect(get_settings().db_path)
    with conn:
        for i in range(10):
            repo.add_echo(conn, device["id"], ok=True, latency_ms=1, detail=str(i), sent_at=f"t{i}")
        repo.prune_echoes(conn, keep=3)
    conn.close()
    assert [e["detail"] for e in client.get("/api/echo-log").json()] == ["9", "8", "7"]


def test_deleting_a_device_removes_its_echoes(onboarded, fake_devices):
    client, device = onboarded
    echo_round(fake_devices)
    client.delete(f"/api/devices/{device['id']}")
    assert client.get("/api/echo-log").json() == []
