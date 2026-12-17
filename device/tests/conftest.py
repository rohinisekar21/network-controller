import sys
import tempfile
from pathlib import Path

import grpc
import pytest
from grpc_tools import protoc

# Generate the gRPC code from the shared .proto into a temp folder, like the Docker build does.
PROTO_DIR = Path(__file__).resolve().parents[2] / "proto"
GENERATED = tempfile.mkdtemp(prefix="device-stubs-")
if protoc.main(["protoc", f"-I{PROTO_DIR}", f"--python_out={GENERATED}",
                f"--grpc_python_out={GENERATED}", str(PROTO_DIR / "device.proto")]) != 0:
    raise RuntimeError("could not generate gRPC code from device.proto")
sys.path.insert(0, GENERATED)

import device_pb2_grpc  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import build_server  # noqa: E402
from app.storage import DeviceStore  # noqa: E402


@pytest.fixture
def settings(tmp_path):
    return Settings(device_id="device-test", device_type="access-point",
                    firmware_version="1.0.0", grpc_port=0, db_path=str(tmp_path / "device.db"))


@pytest.fixture
def stub(settings):
    """A real gRPC server on a random local port, and a client stub connected to it."""
    store = DeviceStore(settings.db_path)
    store.save_identity(settings.device_id, settings.device_type)
    server, port = build_server(settings, store, "localhost:0")
    server.start()
    channel = grpc.insecure_channel(f"localhost:{port}")
    yield device_pb2_grpc.DeviceServiceStub(channel)
    channel.close()
    server.stop(grace=None)
    store.close()
