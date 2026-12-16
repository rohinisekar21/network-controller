# Network Device Controller

Manages simulated network devices: React UI -> REST -> FastAPI controller -> gRPC -> devices.

## Run

    docker compose up --build

- Health check: http://localhost:8000/healthz
- API docs (try every endpoint): http://localhost:8000/docs

## Backend layout

| File | Layer | Job |
|------|-------|-----|
| `backend/app/routes.py` | Routes | HTTP endpoints under `/api`; no business rules |
| `backend/app/services.py` | Service | Rules: duplicate IP / DEVICE_ID (409), immutable management IP (400), unreachable device (504) |
| `backend/app/repository.py` | Repository | The only code that runs SQL |
| `backend/app/db.py` | Database | SQLite schema: `devices`, `device_config`, `status_history` |
| `backend/app/schemas.py` | Validation | Pydantic models; bad input returns 422 |
| `backend/app/device_client.py` | Device access | Interface for talking to devices (stub now, gRPC in Session 2) |
| `backend/app/config.py` | Settings | Values from environment variables |

## Configuration (environment variables)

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

    cd backend
    python3 -m venv ../.venv && ../.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
    ../.venv/bin/python -m pytest -v

## Known limitations (current stage)

- Onboarding uses a stub device client until the gRPC client is added; it accepts any valid IP.
- Config is saved as desired state and marked `out_of_sync`; pushing it to devices comes with gRPC.
