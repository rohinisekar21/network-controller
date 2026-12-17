"""Start the device: open its database, then serve gRPC until stopped."""
import logging
import signal
from concurrent import futures

import grpc

import device_pb2_grpc

from .config import Settings, get_settings
from .service import DeviceService
from .storage import DeviceStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s",
)
log = logging.getLogger("device")


def build_server(settings: Settings, store: DeviceStore, address: str) -> tuple[grpc.Server, int]:
    """Create a gRPC server with our handlers. Returns the server and the port it bound."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    device_pb2_grpc.add_DeviceServiceServicer_to_server(DeviceService(settings, store), server)
    port = server.add_insecure_port(address)
    return server, port


def main() -> None:
    settings = get_settings()
    store = DeviceStore(settings.db_path)
    store.save_identity(settings.device_id, settings.device_type)

    server, port = build_server(settings, store, f"[::]:{settings.grpc_port}")
    server.start()
    log.info("device %s serving gRPC on port %s", settings.device_id, port)

    # `docker stop` sends SIGTERM: finish in-flight calls (up to 5s), then exit.
    signal.signal(signal.SIGTERM, lambda *_: server.stop(grace=5))
    server.wait_for_termination()
    store.close()
    log.info("device %s stopped", settings.device_id)


if __name__ == "__main__":
    main()
