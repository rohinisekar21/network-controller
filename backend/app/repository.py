"""Data access layer: the only module that writes SQL.

Functions here do not commit. The service wraps related writes in `with conn:`
so they succeed or fail together (a transaction).
"""
import sqlite3
from typing import Optional

DEVICE_COLUMNS = """
    d.id, d.device_id, d.ip, d.name, d.device_type, d.location,
    d.status, d.consecutive_failures, d.last_seen, d.created_at, c.sync_status
"""


def _row(row: Optional[sqlite3.Row]) -> Optional[dict]:
    return dict(row) if row is not None else None


# ---------- devices ----------

def list_devices(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        f"SELECT {DEVICE_COLUMNS} FROM devices d JOIN device_config c ON c.device_pk = d.id ORDER BY d.id"
    ).fetchall()
    return [dict(r) for r in rows]


def get_device(conn: sqlite3.Connection, pk: int) -> Optional[dict]:
    row = conn.execute(
        f"SELECT {DEVICE_COLUMNS} FROM devices d JOIN device_config c ON c.device_pk = d.id WHERE d.id = ?",
        (pk,),
    ).fetchone()
    return _row(row)


def find_by_ip(conn: sqlite3.Connection, ip: str) -> Optional[dict]:
    return _row(conn.execute("SELECT * FROM devices WHERE ip = ?", (ip,)).fetchone())


def find_by_device_id(conn: sqlite3.Connection, device_id: str) -> Optional[dict]:
    return _row(conn.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone())


def insert_device(conn: sqlite3.Connection, *, device_id: str, ip: str, name: Optional[str],
                  device_type: Optional[str], status: str, now: str) -> int:
    cur = conn.execute(
        """INSERT INTO devices (device_id, ip, name, device_type, status, last_seen, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (device_id, ip, name, device_type, status, now, now),
    )
    pk = cur.lastrowid
    conn.execute("INSERT INTO device_config (device_pk, updated_at) VALUES (?, ?)", (pk, now))
    return pk


# Whitelist so field names can never come from user input.
_EDITABLE_DEVICE_FIELDS = {"name", "location", "device_type"}


def update_device(conn: sqlite3.Connection, pk: int, fields: dict) -> None:
    fields = {k: v for k, v in fields.items() if k in _EDITABLE_DEVICE_FIELDS}
    if not fields:
        return
    assignments = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE devices SET {assignments} WHERE id = ?", (*fields.values(), pk))


def delete_device(conn: sqlite3.Connection, pk: int) -> bool:
    # ON DELETE CASCADE removes the config row and history too.
    return conn.execute("DELETE FROM devices WHERE id = ?", (pk,)).rowcount > 0


# ---------- configuration ----------

def get_config(conn: sqlite3.Connection, pk: int) -> Optional[dict]:
    row = conn.execute(
        """SELECT device_pk AS device_id, ssid, vlan_id, mac_address, desired_version,
                  applied_version, sync_status, sync_error, updated_at
           FROM device_config WHERE device_pk = ?""",
        (pk,),
    ).fetchone()
    return _row(row)


def save_desired_config(conn: sqlite3.Connection, pk: int, *, ssid: str, vlan_id: int,
                        mac_address: str, sync_status: str, now: str) -> None:
    conn.execute(
        """UPDATE device_config
           SET ssid = ?, vlan_id = ?, mac_address = ?, desired_version = desired_version + 1,
               sync_status = ?, updated_at = ?
           WHERE device_pk = ?""",
        (ssid, vlan_id, mac_address, sync_status, now, pk),
    )


def record_push_success(conn: sqlite3.Connection, pk: int, applied_version: int, now: str) -> None:
    """The device acknowledged `applied_version`. Synced only if that is still the newest desired version."""
    conn.execute(
        """UPDATE device_config
           SET applied_version = ?,
               sync_status = CASE WHEN desired_version = ? THEN 'synced' ELSE 'out_of_sync' END,
               sync_error = NULL, updated_at = ?
           WHERE device_pk = ?""",
        (applied_version, applied_version, now, pk),
    )


def record_push_failure(conn: sqlite3.Connection, pk: int, sync_status: str, error: str, now: str) -> None:
    """Keep the desired config; remember why it did not reach the device."""
    conn.execute(
        "UPDATE device_config SET sync_status = ?, sync_error = ?, updated_at = ? WHERE device_pk = ?",
        (sync_status, error, now, pk),
    )


def import_device_config(conn: sqlite3.Connection, pk: int, *, ssid: str, vlan_id: int,
                         mac_address: str, version: int, now: str) -> None:
    """At onboarding, adopt the config the device already has, so both sides start in sync."""
    conn.execute(
        """UPDATE device_config
           SET ssid = ?, vlan_id = ?, mac_address = ?, desired_version = ?, applied_version = ?,
               sync_status = 'synced', sync_error = NULL, updated_at = ?
           WHERE device_pk = ?""",
        (ssid, vlan_id, mac_address, version, version, now, pk),
    )


def list_unsynced_device_ids(conn: sqlite3.Connection) -> list[int]:
    rows = conn.execute("SELECT device_pk FROM device_config WHERE sync_status != 'synced'").fetchall()
    return [r[0] for r in rows]


# ---------- health ----------

def list_device_ids(conn: sqlite3.Connection) -> list[int]:
    return [r[0] for r in conn.execute("SELECT id FROM devices ORDER BY id").fetchall()]


def get_health(conn: sqlite3.Connection, pk: int) -> Optional[dict]:
    return _row(conn.execute(
        "SELECT id, ip, status, consecutive_failures, last_seen FROM devices WHERE id = ?", (pk,)
    ).fetchone())


def record_echo_success(conn: sqlite3.Connection, pk: int, now: str) -> None:
    conn.execute(
        "UPDATE devices SET consecutive_failures = 0, last_seen = ? WHERE id = ?", (now, pk)
    )


def record_echo_failure(conn: sqlite3.Connection, pk: int) -> int:
    """Count one more missed echo and return the new count."""
    conn.execute("UPDATE devices SET consecutive_failures = consecutive_failures + 1 WHERE id = ?", (pk,))
    return conn.execute("SELECT consecutive_failures FROM devices WHERE id = ?", (pk,)).fetchone()[0]


def set_status(conn: sqlite3.Connection, pk: int, status: str) -> None:
    conn.execute("UPDATE devices SET status = ? WHERE id = ?", (status, pk))


# ---------- echo log ----------

def add_echo(conn: sqlite3.Connection, pk: int, *, ok: bool, latency_ms: float,
             detail: str, sent_at: str) -> None:
    conn.execute(
        "INSERT INTO echo_log (device_pk, sent_at, ok, latency_ms, detail) VALUES (?, ?, ?, ?, ?)",
        (pk, sent_at, int(ok), round(latency_ms, 1), detail),
    )


def list_echoes(conn: sqlite3.Connection, pk: Optional[int], limit: int) -> list[dict]:
    """Newest first; all devices, or one device when pk is given."""
    where, params = ("WHERE e.device_pk = ?", (pk, limit)) if pk is not None else ("", (limit,))
    rows = conn.execute(
        f"""SELECT e.id, e.device_pk, d.device_id, d.name, d.ip, e.sent_at, e.ok, e.latency_ms, e.detail
            FROM echo_log e JOIN devices d ON d.id = e.device_pk
            {where} ORDER BY e.id DESC LIMIT ?""",
        params,
    ).fetchall()
    return [{**dict(r), "ok": bool(r["ok"])} for r in rows]


def last_echo_at(conn: sqlite3.Connection) -> Optional[str]:
    return conn.execute("SELECT MAX(sent_at) FROM echo_log").fetchone()[0]


def prune_echoes(conn: sqlite3.Connection, keep: int) -> None:
    """Keep only the newest `keep` echo rows so the table does not grow forever."""
    conn.execute("DELETE FROM echo_log WHERE id <= (SELECT MAX(id) FROM echo_log) - ?", (keep,))


# ---------- status history ----------

def add_history(conn: sqlite3.Connection, pk: int, status: str, detail: Optional[str], now: str) -> None:
    conn.execute(
        "INSERT INTO status_history (device_pk, status, detail, changed_at) VALUES (?, ?, ?, ?)",
        (pk, status, detail, now),
    )


def list_history(conn: sqlite3.Connection, pk: int) -> list[dict]:
    rows = conn.execute(
        "SELECT status, detail, changed_at FROM status_history WHERE device_pk = ? ORDER BY id DESC",
        (pk,),
    ).fetchall()
    return [dict(r) for r in rows]


# ---------- summary ----------

def summary(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(d.status = 'online'), 0)  AS online,
                  COALESCE(SUM(d.status = 'offline'), 0) AS offline,
                  COALESCE(SUM(d.status = 'unknown'), 0) AS unknown,
                  COALESCE(SUM(c.sync_status != 'synced'), 0) AS out_of_sync
           FROM devices d JOIN device_config c ON c.device_pk = d.id"""
    ).fetchone()
    return dict(row)
