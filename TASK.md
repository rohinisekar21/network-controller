# Task 2: Network Device Controller and Monitoring Application

**Technologies:** React, gRPC, Protocol Buffers, SQLite, Docker, Git

## 1. Objective

Develop a simplified network controller application that manages 4–5 simulated network devices running as Docker containers on a single Linux host.

The controller will provide:

- A React-based UI for device onboarding, configuration, and monitoring.
- A Dockerized backend exposing REST APIs to the frontend.
- gRPC communication using Protocol Buffers between the controller and simulated devices.
- SQLite databases on both the controller and each device for persistent storage.
- Periodic health monitoring using gRPC echo messages every 60 seconds.
- Device configuration management through CRUD operations.
- Daily Git commits with clean, modular, maintainable code.

The application should demonstrate the basic working principles of a cloud-managed WLAN controller.

## 2. System Architecture

The application will consist of three main components.

### A. Controller

Runs as a Docker container and includes:

- FastAPI backend exposing REST APIs.
- gRPC client for communicating with devices.
- SQLite database for storing registered devices and their configurations.
- Background monitoring service.
- Configuration synchronization logic.

### B. React Frontend

A web-based dashboard providing:

- Device onboarding using IP addresses.
- Device listing and management.
- Configuration management (IP, SSID, MAC address, VLAN, etc.).
- Online/offline status monitoring.
- Device health and configuration synchronization status.
- Add, edit, and delete operations.

The React frontend communicates with the controller exclusively through REST APIs.

### C. Simulated Network Devices

Create 4–5 independent Docker containers representing network devices.

Each container will have:

- An assigned IP address on a Docker network.
- A gRPC server.
- Protocol Buffer definitions for communication.
- A local SQLite database.
- APIs for receiving configuration updates and responding to health-check requests.
- A unique identity provided at container start via a `DEVICE_ID` environment variable (the same image is used for all devices; `GetDeviceInfo` returns this identity, and onboarding duplicate checks are based on it along with the IP).

All controller-to-device communication must use gRPC with Protocol Buffers.

## 3. Functional Requirements

### 3.1 Device Onboarding

1. Start the simulated device containers.
2. Assign each device a unique IP address.
3. Enter the device IP address through the React UI.
4. The controller establishes a gRPC connection with the device.
5. Retrieve device information through gRPC.
6. Store the device information in the controller's SQLite database.
7. Display the onboarded device in the React dashboard.

- Duplicate device registrations (same IP or same `DEVICE_ID` already registered) should be rejected with a `409`.
- Onboarding a non-responsive IP must fail gracefully with a clear error — not a crash or timeout of the UI request.

### 3.2 Device Configuration Management

Support CRUD operations for:

- Device name
- MAC address
- SSID
- VLAN ID
- Location
- Device type

**The management IP (the gRPC connection target) is set at onboarding and is immutable afterwards** — IP changes in the UI are not permitted for onboarded devices, since the controller connects to devices at that address. All other fields are freely editable.

Configuration flow:

1. User modifies device configuration through the React UI.
2. React sends the request to the controller using REST.
3. Controller validates and stores the desired configuration in SQLite.
4. Controller pushes the configuration to the corresponding device through gRPC.
5. Device receives and stores the configuration in its local SQLite database.
6. Device returns an acknowledgment including the new configuration version.
7. Controller updates the configuration synchronization status.
8. React UI displays the result.

If configuration delivery fails, the controller should retain the desired configuration and show the device as **out of sync**. When an out-of-sync device next responds to a health echo, the controller automatically re-pushes the desired configuration and clears the out-of-sync state if the device acknowledges it.

### 3.3 Device Health Monitoring

The controller should:

- Send a gRPC echo request to every registered device once every 60 seconds.
- Receive an echo response from each reachable device.
- Mark devices online when they respond successfully.
- Mark devices offline after two consecutive failed requests.
- Record status changes with timestamps in the controller database.
- Display updated status in the React dashboard.

Use a configurable timeout (default 5 seconds) for each echo request.

Health monitoring should execute asynchronously without blocking REST API requests.

### 3.4 Database Requirements

**Controller SQLite database:**

- Registered device information.
- Desired device configuration.
- Configuration synchronization status (synced / out of sync / device unreachable).
- Current device health.
- Device status history.

**Device SQLite database:**

- Device identity.
- Applied configuration.
- Configuration version.
- Last configuration update timestamp.

Data should persist across container restarts using Docker volumes.

### 3.5 REST APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/devices | List devices |
| POST | /api/devices | Onboard device (by IP, via gRPC handshake) |
| GET | /api/devices/{id} | Retrieve device details |
| PUT | /api/devices/{id} | Update device details (management IP not modifiable) |
| DELETE | /api/devices/{id} | Remove device registration |
| GET | /api/devices/{id}/config | Retrieve configuration (controller copy; live device copy when reachable) |
| PUT | /api/devices/{id}/config | Update and push configuration |
| GET | /api/devices/{id}/history | Retrieve status history |
| GET | /api/summary | Device monitoring summary |
| GET | /healthz | Controller health check |

All APIs should support validation, appropriate HTTP status codes, and JSON error responses.

### 3.6 gRPC Services

Define a `.proto` file with the following RPC methods:

| RPC Method | Purpose |
|------------|---------|
| GetDeviceInfo | Retrieve device identity (`DEVICE_ID`) and details |
| ApplyConfiguration | Push configuration from controller to device |
| GetConfiguration | Retrieve the device's applied configuration (with version) |
| Echo | Exchange periodic health-check messages |

Use Protocol Buffers for all request and response messages. Commit only the `.proto` file to Git; generate stub code in the build step, not in the repository.

## 4. Docker Deployment

Use Docker Compose to deploy:

- One controller container.
- One React frontend container.
- Four or five simulated device containers.

All containers should communicate through a dedicated Docker bridge network.

Assign predictable IP addresses to simulated devices (via static container IPs on the network) for onboarding and testing.

The complete application should start using:

```
docker compose up --build
```

## 5. Development Plan

| Day | Tasks | Expected Outcome |
|-----|-------|------------------|
| 1 | Git repository setup, project structure, Docker environment | Development environment ready |
| 2 | FastAPI backend, SQLite schema, REST CRUD APIs | Basic controller functionality |
| 3 | API validation, unit tests, registration storage layer | **Milestone 1: REST APIs operational** |
| 4 | Simulated device containers, device SQLite, Protocol Buffer definitions | Device-side services ready |
| 5 | gRPC communication, device onboarding | Controller-device communication |
| 6 | Configuration push, synchronization, database updates | End-to-end configuration management |
| 7 | React dashboard, device CRUD, configuration UI | **Milestone 2: Functional controller UI** |
| 8 | Periodic gRPC echo, device status, history | Health monitoring operational |
| 9 | Docker Compose integration, testing, documentation | Complete containerized application |
| 10 | End-to-end testing, bug fixes, final demonstration | **Milestone 3: Final delivery** |

**Git requirement:** Commit code changes daily with meaningful commit messages. A clean, incremental commit history is part of the evaluation.

## 6. Code Quality Expectations

The implementation should follow these practices:

- Maintain separate frontend, backend, and device-service directories.
- Separate API routes, business logic, database access, and gRPC communication into distinct layers — this structure is the starting point for the MVC refactor in Task 3.
- Use shared `.proto` definitions for controller-device communication.
- Avoid hardcoded IP addresses, ports, and monitoring intervals (configuration via environment variables).
- Implement structured logging and appropriate error handling.
- Write unit tests for CRUD operations and configuration validation.
- Include integration tests for gRPC communication and health monitoring.
- Maintain a clear README with setup instructions, architecture overview, and known limitations.

## 7. Final Demonstration

Demonstrate the following workflow:

1. Launch the controller, React UI, and five simulated devices.
2. Onboard devices using their assigned IP addresses (including one attempt with a non-existent IP, failing cleanly).
3. Verify device information appears in the controller database and dashboard.
4. Configure SSID, VLAN, and other device parameters through the React UI.
5. Verify the configuration reaches the correct device through gRPC.
6. Confirm the configuration is persisted in both SQLite databases.
7. Demonstrate periodic gRPC echo messages.
8. Stop a device container and verify it transitions to offline after two failed health checks.
9. Restart the container and verify its status returns to online (and, if it was out of sync, that configuration is re-synced automatically).
10. Review the Git repository and daily commit history.
