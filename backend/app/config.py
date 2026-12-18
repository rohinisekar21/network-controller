"""Controller settings, read from environment variables (no hardcoded values)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_path: str
    device_grpc_port: int
    device_timeout_seconds: float
    echo_interval_seconds: float
    offline_after_failures: int
    monitor_enabled: bool


def get_settings() -> Settings:
    return Settings(
        db_path=os.environ.get("DB_PATH", "/data/controller.db"),
        device_grpc_port=int(os.environ.get("DEVICE_GRPC_PORT", "8080")),
        device_timeout_seconds=float(os.environ.get("DEVICE_TIMEOUT_SECONDS", "5")),
        echo_interval_seconds=float(os.environ.get("ECHO_INTERVAL_SECONDS", "60")),
        offline_after_failures=int(os.environ.get("OFFLINE_AFTER_FAILURES", "2")),
        monitor_enabled=os.environ.get("MONITOR_ENABLED", "true").lower() == "true",
    )
