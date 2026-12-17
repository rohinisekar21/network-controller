"""Integration tests: the controller's gRPC client against a real gRPC server on localhost."""
import socket
import time
from concurrent import futures

import grpc
import pytest

import device_pb2 as pb
import device_pb2_grpc
from app.device_client import DeviceConfig, DeviceRejectedError, DeviceUnreachableError
from app.grpc_client import GrpcDeviceClient


class TestDevice(device_pb2_grpc.DeviceServiceServicer):
    """A tiny in-memory device that speaks the real protocol."""
    __test__ = False  # not a pytest test class

    def __init__(self):
        self.config, self.version, self.delay = None, 0, 0.0

    def GetDeviceInfo(self, request, context):
        time.sleep(self.delay)
        return pb.DeviceInfo(device_id="device-int", device_type="access-point", firmware_version="1.0.0")

    def ApplyConfiguration(self, request, context):
        if request.config.vlan_id > 4094:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "vlan_id must be between 1 and 4094")
        self.config, self.version = request.config, request.version
        return pb.ApplyConfigurationResponse(success=True, applied_version=request.version,
                                             updated_at="2026-12-17T10:00:00+00:00")

    def GetConfiguration(self, request, context):
        return pb.GetConfigurationResponse(config=self.config, version=self.version,
                                           updated_at="2026-12-17T10:00:00+00:00" if self.version else "")

    def Echo(self, request, context):
        return pb.EchoResponse(message=request.message, device_id="device-int")


@pytest.fixture
def device():
    servicer = TestDevice()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    device_pb2_grpc.add_DeviceServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    yield servicer, GrpcDeviceClient(port=port, timeout_seconds=1)
    server.stop(grace=None)


def test_get_device_info(device):
    _, client = device
    info = client.get_device_info("127.0.0.1")
    assert info.device_id == "device-int"
    assert info.device_type == "access-point"


def test_apply_then_get_configuration(device):
    _, client = device
    assert client.get_configuration("127.0.0.1").config is None  # nothing applied yet

    result = client.apply_configuration("127.0.0.1", DeviceConfig("Lab", 10, "AA:BB:CC:DD:EE:FF"), 4)
    assert result.applied_version == 4

    applied = client.get_configuration("127.0.0.1")
    assert applied.version == 4
    assert applied.config == DeviceConfig("Lab", 10, "AA:BB:CC:DD:EE:FF")


def test_echo_returns_device_id(device):
    _, client = device
    assert client.echo("127.0.0.1", "ping") == "device-int"


def test_rejected_configuration_raises(device):
    _, client = device
    with pytest.raises(DeviceRejectedError, match="vlan_id"):
        client.apply_configuration("127.0.0.1", DeviceConfig("Lab", 5000, "AA:BB:CC:DD:EE:FF"), 1)


def test_slow_device_times_out(device):
    servicer, client = device
    servicer.delay = 2  # longer than the client's 1s timeout
    started = time.monotonic()
    with pytest.raises(DeviceUnreachableError, match="no response within 1s"):
        client.get_device_info("127.0.0.1")
    assert time.monotonic() - started < 1.9


def test_nothing_listening_is_unreachable():
    with socket.socket() as s:  # find a free port, then close it so nothing listens there
        s.bind(("127.0.0.1", 0))
        free_port = s.getsockname()[1]
    client = GrpcDeviceClient(port=free_port, timeout_seconds=1)
    with pytest.raises(DeviceUnreachableError):
        client.get_device_info("127.0.0.1")
