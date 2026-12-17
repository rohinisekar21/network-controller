"""Device settings from environment variables. The same image runs 5 times with different values."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    device_id: str
    device_type: str
    firmware_version: str
    grpc_port: int
    db_path: str


def get_settings() -> Settings:
    device_id = os.environ.get("DEVICE_ID")
    if not device_id:
        raise RuntimeError("DEVICE_ID environment variable is required")
    return Settings(
        device_id=device_id,
        device_type=os.environ.get("DEVICE_TYPE", "access-point"),
        firmware_version=os.environ.get("FIRMWARE_VERSION", "1.0.0"),
        grpc_port=int(os.environ.get("GRPC_PORT", "8080")),
        db_path=os.environ.get("DB_PATH", "/data/device.db"),
    )
