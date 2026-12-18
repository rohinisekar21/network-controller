"""Integration test: health monitor -> real gRPC client -> real gRPC server that stops and restarts."""
import asyncio
import socket
from concurrent import futures

import grpc
import pytest

import device_pb2_grpc
from app import repository as repo
from app.config import Settings
from app.db import connect, init_db
from app.grpc_client import GrpcDeviceClient
from app.monitor import HealthMonitor
from app.schemas import ConfigUpdate, DeviceCreate
from app.services import DeviceService
from tests.test_grpc_client import TestDevice


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_device(servicer: TestDevice, port: int) -> grpc.Server:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    device_pb2_grpc.add_DeviceServiceServicer_to_server(servicer, server)
    server.add_insecure_port(f"127.0.0.1:{port}")
    server.start()
    return server


@pytest.fixture
def setup(tmp_path):
    port = free_port()
    settings = Settings(db_path=str(tmp_path / "controller.db"), device_grpc_port=port,
                        device_timeout_seconds=1, echo_interval_seconds=60,
                        offline_after_failures=2, monitor_enabled=False)
    init_db(settings.db_path)
    client = GrpcDeviceClient(port, timeout_seconds=1)
    servicer = TestDevice()
    server = start_device(servicer, port)
    conn = connect(settings.db_path)
    yield settings, client, servicer, server, conn, port
    conn.close()


def test_device_goes_offline_and_back_online_with_resync(setup):
    settings, client, servicer, server, conn, port = setup
    service = DeviceService(conn, client)
    monitor = HealthMonitor(settings, client)

    device = service.onboard(DeviceCreate(ip="127.0.0.1"))
    pk = device["id"]
    assert asyncio.run(monitor.check_all()) == {pk: "online"}

    # "docker stop": the device disappears
    server.stop(grace=None)
    asyncio.run(monitor.check_all())
    assert repo.get_device(conn, pk)["status"] == "online"      # one miss is tolerated
    asyncio.run(monitor.check_all())
    assert repo.get_device(conn, pk)["status"] == "offline"     # two misses: offline

    # config changed while it is down: kept, not delivered
    result = service.update_config(pk, ConfigUpdate(ssid="Lab", vlan_id=10, mac_address="AA:BB:CC:DD:EE:FF"))
    assert result["sync_status"] == "unreachable"

    # "docker start": the device comes back on the same address
    server = start_device(servicer, port)
    try:
        assert asyncio.run(monitor.check_all()) == {pk: "online"}
        config = repo.get_config(conn, pk)
        assert config["sync_status"] == "synced"                # re-pushed automatically
        assert servicer.version == config["desired_version"]
        assert [h["status"] for h in repo.list_history(conn, pk)] == ["online", "offline", "online"]
    finally:
        server.stop(grace=None)
