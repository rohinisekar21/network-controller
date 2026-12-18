"""End-to-end test of the running stack: the same steps as the final demonstration.

Start the stack with a short echo interval first, so offline/online happens in seconds:

    ECHO_INTERVAL_SECONDS=5 docker compose up --build -d
    python3 e2e/run_e2e.py            # add --reset to remove devices already onboarded

Talks to the dashboard's address (REST via nginx), and uses `docker compose` to stop/start a
device and to read a device's own SQLite. Uses only the Python standard library.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("BASE_URL", "http://localhost:3000")
DEVICES = {f"172.20.0.{10 + n}": f"device-{n}" for n in range(1, 6)}
TARGET_IP, TARGET_SERVICE = "172.20.0.12", "device-2"   # the device we stop and start
CONFIG = {"ssid": "Demo-WiFi", "vlan_id": 42, "mac_address": "AA:BB:CC:DD:EE:42"}


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def compose(*args):
    return subprocess.run(["docker", "compose", *args], check=True, capture_output=True, text=True).stdout


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        sys.exit(1)


def wait_for(description, predicate, timeout):
    print(f"  ....  waiting for {description} (up to {timeout}s)")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(2)
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="delete devices that are already onboarded")
    parser.add_argument("--timeout", type=int, default=90, help="seconds to wait for status changes")
    args = parser.parse_args()

    print("1. Controller and dashboard are up")
    status, _ = call("GET", "/healthz")
    check(status == 200, f"GET /healthz through the dashboard -> {status}")
    status, existing = call("GET", "/api/devices")
    if existing and args.reset:
        for d in existing:
            call("DELETE", f"/api/devices/{d['id']}")
        existing = []
    check(not existing, "controller starts with no devices (use --reset to clear)")

    print("2. Onboard five devices by IP over gRPC")
    ids = {}
    for ip, device_id in DEVICES.items():
        status, body = call("POST", "/api/devices", {"ip": ip, "name": f"{device_id}-ap"})
        check(status == 201 and body["device_id"] == device_id, f"onboard {ip} -> {status} {body.get('device_id')}")
        ids[ip] = body["id"]
    status, body = call("POST", "/api/devices", {"ip": "172.20.0.11"})
    check(status == 409, f"duplicate IP -> {status}")
    started = time.monotonic()
    status, body = call("POST", "/api/devices", {"ip": "172.20.0.99"})
    check(status == 504, f"non-existent IP -> {status} after {time.monotonic() - started:.1f}s: {body['detail']}")
    status, devices = call("GET", "/api/devices")
    check(len(devices) == 5, "exactly five devices stored")

    print("3. Validation and immutable management IP")
    target = ids[TARGET_IP]
    status, _ = call("PUT", f"/api/devices/{target}/config", {**CONFIG, "vlan_id": 5000})
    check(status == 422, f"VLAN 5000 -> {status}")
    status, _ = call("PUT", f"/api/devices/{target}", {"ip": "172.20.0.50"})
    check(status == 400, f"change management IP -> {status}")

    print("4. Push configuration and verify it on the device")
    status, body = call("PUT", f"/api/devices/{target}/config", CONFIG)
    check(status == 200 and body["sync_status"] == "synced", f"push config -> {body['sync_status']} v{body['applied_version']}")
    row = compose("exec", "-T", TARGET_SERVICE, "python", "-c",
                  "import sqlite3; print(sqlite3.connect('/data/device.db').execute("
                  "'select ssid, vlan_id, mac_address, version from applied_config').fetchone())")
    check("Demo-WiFi" in row and "42" in row, f"{TARGET_SERVICE} SQLite holds {row.strip()}")
    status, body = call("GET", f"/api/devices/{target}/config")
    check(body["live"] and body["live"]["ssid"] == "Demo-WiFi", "GET config shows the live device copy")

    print(f"5. Stop {TARGET_SERVICE}: offline after two missed echoes")
    compose("stop", TARGET_SERVICE)
    offline = wait_for("offline", lambda: call("GET", f"/api/devices/{target}")[1]["status"] == "offline",
                       args.timeout)
    check(offline, f"{TARGET_SERVICE} is offline")
    status, body = call("PUT", f"/api/devices/{target}/config", {**CONFIG, "vlan_id": 43})
    check(body["sync_status"] == "unreachable", f"config change while down is kept as {body['sync_status']}")

    print(f"6. Start {TARGET_SERVICE}: back online and re-synced automatically")
    compose("start", TARGET_SERVICE)
    def recovered():
        device = call("GET", f"/api/devices/{target}")[1]
        return device["status"] == "online" and device["sync_status"] == "synced"
    check(wait_for("online and synced", recovered, args.timeout), f"{TARGET_SERVICE} online and synced")
    status, body = call("GET", f"/api/devices/{target}/config")
    check(body["live"]["vlan_id"] == 43, "device now runs the config saved while it was down (VLAN 43)")
    status, history = call("GET", f"/api/devices/{target}/history")
    check([h["status"] for h in history][:3] == ["online", "offline", "online"], "status history recorded")

    status, summary = call("GET", "/api/summary")
    print(f"\nAll end-to-end checks passed. Summary: {summary}")


if __name__ == "__main__":
    main()
