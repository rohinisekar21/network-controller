"""Request/response shapes. Pydantic rejects bad input with 422 before our code runs."""
from ipaddress import IPv4Address
from typing import Optional

from pydantic import BaseModel, Field, field_validator

MAC_PATTERN = r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$"


# ---------- requests ----------

class DeviceCreate(BaseModel):
    ip: IPv4Address
    name: Optional[str] = Field(None, min_length=1, max_length=64)


class DeviceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=64)
    location: Optional[str] = Field(None, max_length=128)
    device_type: Optional[str] = Field(None, min_length=1, max_length=32)
    # Accepted only so the service can refuse an IP change with a clear message.
    ip: Optional[IPv4Address] = None


class ConfigUpdate(BaseModel):
    ssid: str = Field(min_length=1, max_length=32)        # 802.11 SSIDs are at most 32 bytes
    vlan_id: int = Field(ge=1, le=4094)                    # valid VLAN range
    mac_address: str = Field(pattern=MAC_PATTERN)          # e.g. AA:BB:CC:DD:EE:FF

    @field_validator("mac_address")
    @classmethod
    def normalise_mac(cls, value: str) -> str:
        return value.upper()


# ---------- responses ----------

class DeviceOut(BaseModel):
    id: int
    device_id: str
    ip: str
    name: Optional[str]
    device_type: Optional[str]
    location: Optional[str]
    status: str
    consecutive_failures: int      # echoes missed in a row (offline after OFFLINE_AFTER_FAILURES)
    last_seen: Optional[str]
    created_at: str
    sync_status: str


class LiveConfig(BaseModel):
    """What the device itself reports over gRPC (GetConfiguration)."""
    ssid: Optional[str]
    vlan_id: Optional[int]
    mac_address: Optional[str]
    version: int
    updated_at: Optional[str]


class ConfigOut(BaseModel):
    device_id: int
    # controller copy (desired configuration)
    ssid: Optional[str]
    vlan_id: Optional[int]
    mac_address: Optional[str]
    desired_version: int
    applied_version: int
    sync_status: str                       # synced / out_of_sync / unreachable
    sync_error: Optional[str] = None
    updated_at: Optional[str]
    # live device copy: filled by GET when the device answers
    device_reachable: Optional[bool] = None
    live: Optional[LiveConfig] = None


class HistoryEntry(BaseModel):
    status: str
    detail: Optional[str]
    changed_at: str


class EchoEntry(BaseModel):
    id: int
    device_pk: int
    device_id: str
    name: Optional[str]
    ip: str
    sent_at: str
    ok: bool                    # True = the device replied
    latency_ms: Optional[float]
    detail: Optional[str]


class MonitorInfo(BaseModel):
    enabled: bool
    echo_interval_seconds: float
    device_timeout_seconds: float
    offline_after_failures: int
    last_round_at: Optional[str]


class Summary(BaseModel):
    total: int
    online: int
    offline: int
    unknown: int
    out_of_sync: int
