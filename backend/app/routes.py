"""HTTP layer: turns requests into service calls. No business rules here."""
from typing import Iterator

from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status

from .config import get_settings
from .db import connect
from .device_client import DeviceClient
from .grpc_client import GrpcDeviceClient
from .schemas import (ConfigOut, ConfigUpdate, DeviceCreate, DeviceOut, DeviceUpdate,
                      EchoEntry, HistoryEntry, MonitorInfo, Summary)
from .services import DeviceService

router = APIRouter(prefix="/api")


# ---------- dependencies (tests can swap these out) ----------

def get_db() -> Iterator:
    conn = connect(get_settings().db_path)
    try:
        yield conn
    finally:
        conn.close()


def get_device_client() -> DeviceClient:
    settings = get_settings()
    return GrpcDeviceClient(settings.device_grpc_port, settings.device_timeout_seconds)


def get_service(conn=Depends(get_db), client: DeviceClient = Depends(get_device_client)) -> DeviceService:
    return DeviceService(conn, client)


# ---------- devices ----------

@router.get("/devices", response_model=list[DeviceOut])
def list_devices(service: DeviceService = Depends(get_service)):
    return service.list_devices()


@router.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def onboard_device(body: DeviceCreate, service: DeviceService = Depends(get_service)):
    return service.onboard(body)


@router.get("/devices/{device_id}", response_model=DeviceOut)
def get_device(device_id: int, service: DeviceService = Depends(get_service)):
    return service.get_device(device_id)


@router.put("/devices/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, body: DeviceUpdate, service: DeviceService = Depends(get_service)):
    return service.update_device(device_id, body)


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: int, service: DeviceService = Depends(get_service)):
    service.delete_device(device_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- configuration ----------

@router.get("/devices/{device_id}/config", response_model=ConfigOut)
def get_config(device_id: int, service: DeviceService = Depends(get_service)):
    return service.get_config(device_id)


@router.put("/devices/{device_id}/config", response_model=ConfigOut)
def update_config(device_id: int, body: ConfigUpdate, service: DeviceService = Depends(get_service)):
    return service.update_config(device_id, body)


# ---------- monitoring ----------

@router.get("/devices/{device_id}/history", response_model=list[HistoryEntry])
def get_history(device_id: int, service: DeviceService = Depends(get_service)):
    return service.history(device_id)


@router.get("/summary", response_model=Summary)
def get_summary(service: DeviceService = Depends(get_service)):
    return service.summary()


@router.get("/echo-log", response_model=list[EchoEntry])
def get_echo_log(device_id: Optional[int] = Query(None, description="Only this device (controller id)"),
                 limit: int = Query(50, ge=1, le=500),
                 service: DeviceService = Depends(get_service)):
    """The most recent health-check echoes, newest first."""
    return service.echo_log(device_id, limit)


@router.get("/monitor", response_model=MonitorInfo)
def get_monitor(service: DeviceService = Depends(get_service)):
    """Health monitor settings and when the last echo round ran."""
    settings = get_settings()
    return {
        "enabled": settings.monitor_enabled,
        "echo_interval_seconds": settings.echo_interval_seconds,
        "device_timeout_seconds": settings.device_timeout_seconds,
        "offline_after_failures": settings.offline_after_failures,
        "last_round_at": service.last_echo_at(),
    }
