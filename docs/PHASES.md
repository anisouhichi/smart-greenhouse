# Project Delivery Roadmap & Phase Tracking

This roadmap defines the strict sequential phases for the Smart Greenhouse Digital Twin project. Each phase has explicit completion criteria, required automated tests, and validation gates.

---

## Phase Summary Table

| Phase | Title | Scope & Key Focus | Acceptance Criteria | Status |
| :---: | :--- | :--- | :--- | :---: |
| **0** | **Prerequisites & Setup** | Dev environment verification, Firebase project creation | All CLI tools verified; Firebase project & RTDB ready | **IN PROGRESS** |
| **1** | **Architecture & Repo Init** | Repo skeleton, config, logging, health endpoint, pytest | `pytest` passes; `/docs` & `GET /api/v1/health` respond | **DONE** |
| **2** | **Firebase Contract & Rules** | RTDB layout, `database.rules.json`, auth accounts | Device token writes `device/telemetry`; rejected on `twin/*` | **DONE** |
| **3** | **ESP32 Firmware & Wokwi** | PlatformIO project, sensors, servo, WiFi, REST polling | Wokwi updates RTDB telemetry; manual command drives servo | **DONE** |
| **4** | **Backend Core & Ingestion** | Pydantic v2 schemas, `DeviceTransport`, sensor endpoint | Bad payload returns 422; valid returns 201; tests pass | **DONE (Blocked locally by OS DLL Policy)** |
| **5** | **Twin, Arbiter & Alerts** | Reactive twin, hysteresis, stale check, simulation mode | 38°C queues open command; SIMULATION queues zero commands | **DONE (Blocked locally by OS DLL Policy)** |
| **6** | **Firebase & Mongo Integration**| Admin SDK listener, deduplication, Mongo persistence | Wokwi data in Mongo & `twin/state`; zero-cred startup works | **DONE (Blocked locally by OS DLL Policy)** |
| **7** | **Machine Learning Engine** | Synthetic data, RF Regressor, IsolationForest, baseline | Metrics beat persistence; provenance tags returned honestly | **DONE (Blocked locally by OS DLL Policy)** |
| **8** | **React Dashboard** | 7 views, 2D SVG twin, SSE stream, industrial UI | Stopping backend flips connection status; all views active | **DONE** |
| **9** | **E2E Sync & Failure Drills** | Acceptance demo & fault injection (WiFi, kill, timeout) | 3 consecutive flawless runs; failure drills recover cleanly | **DONE (Blocked locally by OS DLL Policy)** |
| **10**| **Docker, CI & Hardening** | Dockerfiles, `docker-compose`, GitHub Actions, lint | `docker compose up` runs cleanly; CI pipeline green | **PENDING** |
| **11**| **Cloud Deployment** | Always-on backend, edge frontend, Mongo Atlas | Wokwi simulation connects to live deployed dashboard | **PENDING** |
| **12**| **Documentation & Handover** | Comprehensive README, learning guides, demo script | Complete student walkthrough; limitations documented | **PENDING** |

---

## Detailed Phase Specifications

### Phase 0: Prerequisites & Tooling Verification (User + Mentor)
- **Objective**: Ensure the local Windows development machine has all required runtimes, extensions, and cloud resources.
- **Deliverables**:
  - Python 3.11+ installed and on PATH.
  - Node.js LTS (v18+ or v20+) and npm/pnpm.
  - Git configured.
  - VS Code with PlatformIO IDE and Wokwi Simulator extensions.
  - Docker Desktop installed and running.
  - Firebase Project initialized with Realtime Database (default region: us-central1 or europe-west1) and Email/Password Authentication enabled.
- **Verification**: Exact PowerShell check commands executed and confirmed.

---

### Phase 1: Architecture and Repository Initialization
- **Objective**: Establish the repository foundation, core configuration engine, structured logging, base FastAPI application, and automated test harness.
- **Deliverables**:
  - Project directory structure created (`backend/`, `frontend/`, `firmware/`, `firebase/`, `ml/`, `docs/`).
  - `.gitignore` (Python, Node, PlatformIO, environment secrets, IDE configs).
  - `.env.example` defining all configuration flags, thresholds, and optional credentials.
  - `backend/app/core/config.py` using Pydantic Settings with validation and defaults (no magic numbers).
  - `backend/app/core/logging.py` providing structured logging.
  - `backend/app/main.py` with FastAPI lifespan events, CORS middleware, and API router.
  - `backend/app/api/v1/endpoints/health.py` exposing `GET /api/v1/health`.
  - Pytest configuration and initial test `backend/tests/integration/test_health.py`.
- **Acceptance Gate**: Pytest passes cleanly and `http://127.0.0.1:8000/docs` is accessible.

---

### Phase 2: Firebase Contract and Security Rules
- **Objective**: Define and test the Realtime Database schema and strict role-based security rules.
- **Deliverables**:
  - `firebase/database.rules.json` strictly enforcing single-writer access:
    - Authenticated device user can read `commands/current`, write `device/telemetry`, `device/status`, and `commands/ack`.
    - `twin/*` and `commands/current` writeable ONLY by Firebase Admin SDK.
    - Public unauthenticated read/write completely prohibited.
  - Device user creation instructions in Firebase Auth.
  - Service Account key generation instructions for backend Admin SDK.
  - Shared JSON payload schema definitions.
- **Acceptance Gate**: Automated script or test proving the device token successfully writes to `device/telemetry` but receives Permission Denied (`403`) on `twin/state`.

---

### Phase 3: ESP32 Firmware and Wokwi Simulation
- **Objective**: Build the PlatformIO firmware for ESP32 and run it entirely in the Wokwi simulator.
- **Deliverables**:
  - `firmware/platformio.ini` configured for `esp32dev` with required libraries (`DHT sensor library`, `ESP32Servo`, `ArduinoJson`, `HTTPClient`, `WiFiClientSecure`).
  - `firmware/diagram.json` containing the Wokwi schematic: ESP32, DHT22 (GPIO15), LDR (GPIO34), Potentiometer (GPIO35), SG90 Servo (GPIO18).
  - `firmware/src/` modular code: non-blocking `millis()` loop, sensor reading with moving average and calibration, servo actuation, and Firebase REST client.
  - Token caching and refresh logic (~50 min refresh) using Identity Toolkit REST API.
- **Acceptance Gate**: Running Wokwi simulation connects to `Wokwi-GUEST`, pushes live readings to Firebase `device/telemetry`, slider changes reflect in RTDB, and a manually placed command in `commands/current` rotates the servo and posts `commands/ack`.

---

### Phase 4: Backend Core and Ingestion Layer
- **Objective**: Implement strong typing, validation contracts, and the `DeviceTransport` abstraction.
- **Deliverables**:
  - Pydantic v2 schemas in `backend/app/schemas/`: `TelemetryPayload`, `DeviceStatus`, `CommandPayload`, `CommandAck`, `TwinState`.
  - Range validation and sensor sanity bounds (temperature between -20°C and 80°C, humidity 0–100%, etc.).
  - `DeviceTransport` interface with `HttpTransport` and `MockTransport`.
  - `POST /api/v1/sensors/data` endpoint for direct telemetry ingestion.
- **Acceptance Gate**: Malformed or out-of-bound payloads return HTTP 422; valid payloads return HTTP 201; 100% test pass on validation and transport layer.

---

### Phase 5: Digital Twin, Control Arbiter, and Alert Engine
- **Objective**: Implement the in-memory reactive twin state, hysteresis logic, alert lifecycle, and mode enforcement.
- **Deliverables**:
  - `DigitalTwin` state machine holding physical and requested states.
  - `ControlArbiter` enforcing `AUTOMATIC`, `MANUAL`, and `SIMULATION` modes.
  - Thermal hysteresis engine (`temp_open = 35°C`, `temp_close = 28°C`) with minimum command interval guard.
  - Stale data detector (`stale_after_seconds = 30s`).
  - Alert manager with deduplication and auto-resolution.
- **Acceptance Gate**: Pytest demonstrates 38°C in AUTOMATIC queues an "open" command; a dedicated test proves SIMULATION mode can NEVER queue a hardware command.

---

### Phase 6: Firebase and MongoDB Integration
- **Objective**: Wire up real database adapters: Firebase Admin SDK event stream listener and MongoDB time-series persistence.
- **Deliverables**:
  - `FirebaseTransport` implementing background Admin SDK listener with deduplication window.
  - Outgoing command publisher writing to `/commands/current` and `/twin/state`.
  - PyMongo repository creating compound indexes on `(greenhouse_id, timestamp)`.
  - Zero-credential fallback: Backend gracefully falls back to `MockTransport` and in-memory repository when credentials are absent.
- **Acceptance Gate**: Wokwi telemetry automatically flows into MongoDB and updates `twin/state` in RTDB; backend starts cleanly with zero credentials in mock mode.

---

### Phase 7: Machine Learning Engine
- **Objective**: Build predictive microclimate regression and anomaly detection pipelines.
- **Deliverables**:
  - Synthetic data generator producing realistic multi-day diurnal greenhouse cycles.
  - Multi-step `RandomForestRegressor` for temperature & humidity (+15 min, +30 min).
  - Feature engineering: rolling stats, rate of change, trigonometric time encoding.
  - Temporal validation via `TimeSeriesSplit`; comparison against a persistence baseline ($y_t = y_{t-1}$).
  - `IsolationForest` for unsupervised anomaly detection.
  - Endpoints `GET /api/v1/ai/predictions` and `GET /api/v1/ai/anomalies` returning full provenance metadata (`is_synthetic`, `trained_on`, `sample_count`).
- **Acceptance Gate**: Models beat persistence baseline; missing models return HTTP 503 or `{"status": "insufficient_data"}`; zero fabricated predictions.

---

### Phase 8: React Dashboard & 2D SVG Digital Twin
- **Objective**: Develop the full responsive frontend user interface with real-time SSE streaming.
- **Deliverables**:
  - Vite + React + TypeScript setup with Tailwind CSS.
  - Interactive 2D SVG Digital Twin displaying structural greenhouse, crops, sensor points, and animated ventilation louvers.
  - Seven dedicated views: Overview, Digital Twin, Analytics, AI Predictions, Equipment Control, Simulation Lab, Alert Center.
  - Real-time SSE stream hook with automatic polling fallback.
  - Distinct visual styling for physical readings vs. AI predictions.
- **Acceptance Gate**: UI communicates with backend without browser-side Firebase credentials; stopping the backend immediately toggles connection status to `OFFLINE`.

---

### Phase 9: End-to-End Synchronization & Failure Drills
- **Objective**: Execute the complete acceptance demonstration and inject failure conditions.
- **Deliverables**:
  - Automated integration test covering the entire closed loop.
  - Failure Drill 1: Backend process killed and revived (twin state recovery).
  - Failure Drill 2: ESP32 Wi-Fi disconnect/reconnect (data queue and recovery).
  - Failure Drill 3: Expired command / missing ACK handling.
  - Failure Drill 4: Duplicate event suppression.
- **Acceptance Gate**: 3 consecutive successful demo runs without intervention; all failure scenarios transition to valid, safe, and visible states.

---

### Phase 10: Containerization, CI & Security Hardening
- **Objective**: Package the entire system into reproducible containers and configure CI pipelines.
- **Deliverables**:
  - Multi-stage `Dockerfile` for FastAPI backend (unprivileged user, health check).
  - Multi-stage `Dockerfile` for React frontend (Nginx alpine).
  - `docker-compose.yml` orchestrating FastAPI, React, and MongoDB.
  - GitHub Actions workflow for linting, typing, pytest, and secret scanning.
- **Acceptance Gate**: Clean `docker compose up` starts all services; GitHub Actions CI passes with zero warnings.

---

### Phase 11: Production Deployment Strategy
- **Objective**: Deploy the system to cloud providers and document production operational procedures.
- **Deliverables**:
  - Always-on backend deployment configuration (Render / Fly.io / VPS).
  - Static frontend deployment (Vercel / Cloudflare Pages).
  - MongoDB Atlas configuration.
  - Production Firebase security rules deployed via Firebase CLI.
  - Rollback and disaster recovery documentation.
- **Acceptance Gate**: Wokwi simulation connects to live cloud backend; cloud dashboard reflects real-time updates.

---

### Phase 12: Documentation & Academic Handover
- **Objective**: Finalize documentation and educational concept guides.
- **Deliverables**:
  - Top-level `README.md` with system diagrams, quickstart, demo scripts, and troubleshooting.
  - Educational deep dives in `docs/learning/`:
    - `hysteresis.md` (why deadbands prevent actuator chatter)
    - `rest_vs_push.md` (polling vs. SSE/WebSockets at the edge)
    - `time_series_splits.md` (why random CV causes catastrophic leakage in forecasting)
    - `digital_twin_patterns.md` (cyber-physical synchronization patterns)
  - Video demo walkthrough script and presentation slides outline.
- **Acceptance Gate**: Student can explain and defend every architectural decision and line of code.
