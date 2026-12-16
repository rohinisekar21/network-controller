"""SQLite connection and schema for the controller database."""
import sqlite3
from pathlib import Path

SCHEMA = """
-- One row per onboarded device. ip and device_id are UNIQUE so duplicates are impossible.
CREATE TABLE IF NOT EXISTS devices (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id            TEXT NOT NULL UNIQUE,
    ip                   TEXT NOT NULL UNIQUE,
    name                 TEXT,
    device_type          TEXT,
    location             TEXT,
    status               TEXT NOT NULL DEFAULT 'unknown',   -- online / offline / unknown
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_seen            TEXT,
    created_at           TEXT NOT NULL
);

-- Desired configuration (what the controller wants) and its sync state.
CREATE TABLE IF NOT EXISTS device_config (
    device_pk       INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    ssid            TEXT,
    vlan_id         INTEGER,
    mac_address     TEXT,
    desired_version INTEGER NOT NULL DEFAULT 0,
    applied_version INTEGER NOT NULL DEFAULT 0,
    sync_status     TEXT NOT NULL DEFAULT 'synced',  -- synced / out_of_sync / unreachable
    updated_at      TEXT
);

-- Every online/offline change, with a timestamp.
CREATE TABLE IF NOT EXISTS status_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    device_pk  INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    status     TEXT NOT NULL,
    detail     TEXT,
    changed_at TEXT NOT NULL
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may run a request's steps on different worker threads.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
