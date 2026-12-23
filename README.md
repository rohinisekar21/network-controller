# Network Device Controller

A simplified cloud-managed network controller. It onboards, configures and monitors five simulated
network devices, each running in its own Docker container.

```
Browser ──> frontend (React + nginx, :3000) ──REST /api──> controller (FastAPI + SQLite, :8000)
                                                               │  gRPC + Protocol Buffers, port 8080
                                                               ▼
                                     device-1 … device-5 (gRPC server + own SQLite each)
```

- **React dashboard** talks to the controller only through REST.
- **Controller** stores devices, desired configuration, sync status, health and status history in SQLite,
  pushes configuration over gRPC, and echoes every device every 60 seconds.
- **Devices** are one image run five times. Each answers four RPCs and keeps its applied configuration
  in its own SQLite file on a Docker volume.

## Demo video

▶️ **[Watch the demo (6.5 min)](https://github.com/rohinisekar21/network-controller/releases/download/v!.0/Network.controller.mov)**: onboarding,
error handling, configuration push, a device going offline and recovering, and the health log.
The video is attached to the [Task 2 Video release](https://github.com/rohinisekar21/network-controller/releases).

## Run

Requirements: Docker with Compose.

    docker compose up --build

| What | Where |
|------|-------|
| Dashboard | http://localhost:3000 |
| REST API docs (Swagger) | http://localhost:8000/docs |
| Controller health | http://localhost:8000/healthz |

All containers share one bridge network, `172.20.0.0/24`:

| Container | IP | Notes |
|-----------|----|-------|
| controller | 172.20.0.2 | REST on host port 8000 |
| frontend | 172.20.0.3 | host port 3000; forwards `/api` to the controller |
| device-1 … device-5 | 172.20.0.11 … 172.20.0.15 | gRPC on port 8080, `DEVICE_ID` = device-1 … device-5 |

Onboard a device by typing its IP in the dashboard. Stop everything with `docker compose down`
(add `-v` to also delete all stored data).

Device:

| Variable | Default | Meaning |
|----------|---------|---------|
| `DEVICE_ID` | required | Unique identity returned by `GetDeviceInfo` |
| `DEVICE_TYPE` | `access-point` | Reported by `GetDeviceInfo` |
| `GRPC_PORT` | `8080` | gRPC listen port |
| `DB_PATH` | `/data/device.db` | Device SQLite file (volume `deviceN-data`) |

Frontend: `CONTROLLER_URL` (default `http://controller:8000`), where nginx forwards `/api`.

## How it works

### Onboarding (`POST /api/devices`)
1. Validate the IP (422 if invalid). Reject an IP that is already registered (409).
2. Call `GetDeviceInfo` on `<ip>:8080` with a 5 s timeout. No answer → **504**, nothing saved.
3. Reject a `DEVICE_ID` that is already registered (409).
4. Save the device, its empty config row and an "online, onboarded" history entry in one transaction.
5. If the device already has configuration (`GetConfiguration`), adopt it so both sides start in sync.

The management IP cannot be changed afterwards (`PUT /api/devices/{id}` with a different IP → 400).

### Configuration (`PUT /api/devices/{id}/config`)
1. Validate SSID (1–32 chars), VLAN (1–4094) and MAC (`AA:BB:CC:DD:EE:FF`); 422 otherwise.
2. Save it as the **desired** configuration first; `desired_version` goes up by one.
3. Push it with `ApplyConfiguration`. The device validates it, stores it in its SQLite and returns the applied version.
4. Record `sync_status`: `synced` (device acknowledged this version), `unreachable` (no answer; config kept,
   `sync_error` says why) or `out_of_sync` (device refused it, or a newer version was saved meanwhile).

`GET /api/devices/{id}/config` returns the controller copy plus the device's live copy (`live`, `device_reachable`).

### Health monitoring
A background asyncio task sends `Echo` to every device every `ECHO_INTERVAL_SECONDS`. Each echo runs in a
worker thread, so devices are checked in parallel and REST requests are never blocked.

- Reply → failure count reset, `last_seen` updated, status `online`.
- No reply within the timeout → failure count + 1; at 2 in a row → status `offline`.
- Every online/offline change is written to `status_history` with a timestamp (`GET /api/devices/{id}/history`).
- When a device that is not `synced` replies, the controller re-pushes its desired configuration automatically.

## REST API

| Method | Endpoint | Success | Errors |
|--------|----------|---------|--------|
| GET | `/api/devices` | 200 | |
| POST | `/api/devices` `{"ip", "name"?}` | 201 | 409 duplicate, 422 bad IP, 504 no response |
| GET | `/api/devices/{id}` | 200 | 404 |
| PUT | `/api/devices/{id}` `{"name"?, "location"?, "device_type"?}` | 200 | 400 IP change, 404, 422 |
| DELETE | `/api/devices/{id}` | 204 | 404 |
| GET | `/api/devices/{id}/config` | 200 | 404 |
| PUT | `/api/devices/{id}/config` `{"ssid", "vlan_id", "mac_address"}` | 200 | 404, 422 |
| GET | `/api/devices/{id}/history` | 200 | 404 |
| GET | `/api/summary` | 200 | |
| GET | `/healthz` | 200 | |

Errors are JSON: `{"detail": "message"}`, or a list of field errors for 422.

## gRPC contract (`proto/device.proto`)

| RPC | Purpose |
|-----|---------|
| `GetDeviceInfo` | Device identity (`DEVICE_ID`), type, firmware |
| `ApplyConfiguration` | Store a configuration and version; invalid values → `INVALID_ARGUMENT` |
| `GetConfiguration` | Applied configuration, version and update time |
| `Echo` | Health check; returns the message and the device ID |

Only the `.proto` file is in Git. The controller and device Dockerfiles generate the Python code from it during the build.

## Project layout

```
proto/device.proto           shared gRPC contract
backend/app/
  routes.py                  REST endpoints (HTTP only)
  services.py                business rules: onboarding, IP immutability, config sync, health rules
  repository.py              all SQL
  db.py                      controller SQLite schema and migrations
  schemas.py                 Pydantic request/response models (validation)
  device_client.py           interface for talking to devices
  grpc_client.py             gRPC implementation of that interface
  monitor.py                 periodic echo task
  config.py                  environment settings
backend/tests/               unit tests, gRPC and monitor integration tests
device/app/
  service.py                 gRPC handlers for the four RPCs
  storage.py                 device SQLite: identity, applied config, version, timestamp
  main.py                    starts the gRPC server
device/tests/                tests against a real local gRPC server
frontend/src/
  api.js                     the only code that calls the REST API
  App.jsx                    page, refresh every 10 s
  components/                summary, onboarding, device table, config/details/history panel
e2e/run_e2e.py               end-to-end test of the running stack
```
