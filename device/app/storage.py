"""The device's own SQLite database: its identity and the configuration it has applied."""
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

SCHEMA = """
-- Exactly one row (id = 1): who this device is.
CREATE TABLE IF NOT EXISTS identity (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    device_id   TEXT NOT NULL,
    device_type TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

-- Exactly one row (id = 1): the configuration in use, its version and when it changed.
CREATE TABLE IF NOT EXISTS applied_config (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    ssid        TEXT,
    vlan_id     INTEGER,
    mac_address TEXT,
    version     INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DeviceStore:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        # gRPC serves calls on several threads; one connection guarded by a lock is enough here.
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(SCHEMA)
            self._conn.execute("INSERT OR IGNORE INTO applied_config (id) VALUES (1)")

    def save_identity(self, device_id: str, device_type: str) -> None:
        """Record identity on first start; keep it in step with DEVICE_ID on later starts."""
        with self._lock, self._conn:
            self._conn.execute(
                """INSERT INTO identity (id, device_id, device_type, created_at) VALUES (1, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET device_id = excluded.device_id,
                                                 device_type = excluded.device_type""",
                (device_id, device_type, _now()),
            )

    def get_identity(self) -> Optional[dict]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM identity WHERE id = 1").fetchone()
        return dict(row) if row else None

    def get_config(self) -> dict:
        with self._lock:
            row = self._conn.execute(
                "SELECT ssid, vlan_id, mac_address, version, updated_at FROM applied_config WHERE id = 1"
            ).fetchone()
        return dict(row)

    def apply_config(self, *, ssid: str, vlan_id: int, mac_address: str, version: int) -> dict:
        now = _now()
        with self._lock, self._conn:
            self._conn.execute(
                """UPDATE applied_config
                   SET ssid = ?, vlan_id = ?, mac_address = ?, version = ?, updated_at = ?
                   WHERE id = 1""",
                (ssid, vlan_id, mac_address, version, now),
            )
        return self.get_config()

    def close(self) -> None:
        self._conn.close()
