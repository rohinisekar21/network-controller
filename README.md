# Network Device Controller

Manages simulated network devices: React UI -> REST -> FastAPI controller -> gRPC -> devices.

```
Browser ──> frontend (nginx + React, :3000) ──REST /api──> controller (FastAPI + SQLite, :8000)
                                                               │ gRPC :8080
                                    device-1 … device-5 (gRPC server + own SQLite each)
```

## Run

    docker compose up --build

- Dashboard: http://localhost:3000
- Health check: http://localhost:8000/healthz
- API docs (try every endpoint): http://localhost:8000/docs

This starts the controller and five simulated devices on one Docker bridge network (`172.20.0.0/24`):

| Container | IP | DEVICE_ID |
|-----------|----|-----------|
| controller | 172.20.0.2 (REST on host port 8000) | |
| frontend | 172.20.0.3 (host port 3000) | |
| device-1 … device-5 | 172.20.0.11 … 172.20.0.15 (gRPC port 8080) | device-1 … device-5 |

## Backend layout

| File | Layer | Job |
|------|-------|-----|
| `backend/app/routes.py` | Routes | HTTP endpoints under `/api`; no business rules |
| `backend/app/services.py` | Service | Rules: duplicate IP / DEVICE_ID (409), immutable management IP (400), unreachable device (504) |
| `backend/app/repository.py` | Repository | The only code that runs SQL |
| `backend/app/db.py` | Database | SQLite schema: `devices`, `device_config`, `status_history` |
| `backend/app/schemas.py` | Validation | Pydantic models; bad input returns 422 |
| `backend/app/device_client.py` | Device access | Interface the service uses to talk to devices |
| `backend/app/grpc_client.py` | Device access | gRPC implementation: one call per request, with timeout; maps gRPC errors to unreachable / rejected |
| `backend/app/config.py` | Settings | Values from environment variables |

## Configuration push and sync

`PUT /api/devices/{id}/config`:

1. Validate (422 on bad input) and save the desired config in the controller database; `desired_version` goes up by one.
2. Push it to the device with `ApplyConfiguration`.
3. Record the result in `sync_status`:
   - `synced`: the device acknowledged the newest desired version,
   - `unreachable`: the device did not answer; desired config is kept and `sync_error` says why,
   - `out_of_sync`: the device refused it, or a newer version was saved meanwhile.

`GET /api/devices/{id}/config` returns the controller copy plus the device's live copy (`live`, `device_reachable`) read with `GetConfiguration`.
When a device that already has configuration is onboarded, the controller adopts that configuration so both start in sync.

## Dashboard (`frontend/`)

React (Vite) app served by nginx, which forwards `/api` to the controller (`CONTROLLER_URL`), so the browser talks only REST to one address.

| File | Job |
|------|-----|
| `src/api.js` | The only code that calls the REST API; turns JSON errors into readable messages |
| `src/App.jsx` | Loads devices and summary, refreshes every 10 s |
| `src/components/OnboardForm.jsx` | Onboard by IP; shows 409 / 504 / 422 errors |
| `src/components/DeviceTable.jsx` | Device list with online and sync status, manage and delete |
| `src/components/ConfigTab.jsx` | SSID / VLAN / MAC form; desired vs live device values side by side |
| `src/components/DetailsTab.jsx` | Edit name, location, type; management IP shown read-only |
| `src/components/HistoryTab.jsx` | Status history |

For development without Docker: `cd frontend && npm install && npm run dev` (http://localhost:5173, proxies `/api` to `localhost:8000`).

## Simulated devices (`device/`)

One image, run five times; each container gets its identity from `DEVICE_ID`.

| File | Job |
|------|-----|
| `proto/device.proto` | Shared gRPC contract: `GetDeviceInfo`, `ApplyConfiguration`, `GetConfiguration`, `Echo` |
| `device/app/service.py` | gRPC handlers; rejects invalid config with `INVALID_ARGUMENT` |
| `device/app/storage.py` | Device SQLite: identity, applied config, version, last update time |
| `device/app/main.py` | Starts the gRPC server on `GRPC_PORT` |
| `device/Dockerfile` | Generates Python gRPC code from the `.proto` during the build (generated code is not committed) |

Each device keeps its database on its own volume (`device1-data` … `device5-data`), so applied config survives restarts.

| Variable | Default | Meaning |
|----------|---------|---------|
| `DEVICE_ID` | required | Unique device identity |
| `DEVICE_TYPE` | `access-point` | Reported by `GetDeviceInfo` |
| `GRPC_PORT` | `8080` | gRPC listen port |
| `DB_PATH` | `/data/device.db` | Device SQLite file |

## Controller configuration (environment variables)

| Variable | Default | Meaning |
|----------|---------|---------|
| `DB_PATH` | `/data/controller.db` | Controller SQLite file (on the `controller-data` volume) |
| `DEVICE_GRPC_PORT` | `8080` | Port every device's gRPC server listens on |
| `DEVICE_TIMEOUT_SECONDS` | `5` | Timeout for each call to a device |

## REST API

| Method | Endpoint | Success | Errors |
|--------|----------|---------|--------|
| GET | `/api/devices` | 200 | |
| POST | `/api/devices` `{"ip": "...", "name": "..."}` | 201 | 409 duplicate, 422 bad IP, 504 no response |
| GET | `/api/devices/{id}` | 200 | 404 |
| PUT | `/api/devices/{id}` | 200 | 400 IP change, 404, 422 |
| DELETE | `/api/devices/{id}` | 204 | 404 |
| GET | `/api/devices/{id}/config` | 200 | 404 |
| PUT | `/api/devices/{id}/config` `{"ssid", "vlan_id", "mac_address"}` | 200 | 404, 422 |
| GET | `/api/devices/{id}/history` | 200 | 404 |
| GET | `/api/summary` | 200 | |

All errors are JSON: `{"detail": ...}`.

## Tests

    python3 -m venv .venv
    .venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt \
                          -r device/requirements.txt -r device/requirements-dev.txt
    (cd backend && ../.venv/bin/python -m pytest -v)   # controller: CRUD, validation, config sync, gRPC client
    (cd device  && ../.venv/bin/python -m pytest -v)   # device: real gRPC server on a local port

## Known limitations (current stage)

- Health monitoring (60 s echo, online/offline after two failures, automatic re-push to out-of-sync devices) is not implemented yet; `status` is set at onboarding only.
- A config push happens during the REST request, so a down device makes that request wait up to `DEVICE_TIMEOUT_SECONDS`.
- No authentication on the API or dashboard.
