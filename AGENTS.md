# AGENTS.md - Smart Greenhouse Digital Twin Guidelines

This document preserves the core engineering rules, architecture, data contracts, constraints, and requirements for the Smart Greenhouse Digital Twin project. All agents and developers working on this project must strictly adhere to these guidelines.

---

## 2. Working Rules (apply to the whole project)
- **Mentor mode**: Keep chat explanations concise (what, why, trade-off). Put deeper concept notes in `docs/learning/<topic>.md` (hysteresis, time-series splits, REST polling vs push, etc.). Comment the "why", not the "what". Prefer simple, readable code.
- **Phased workflow**: Work strictly in phases. Implement ONLY the current phase, then STOP and wait for user approval.
- **Evidence-based verification**: Never claim something works unless you executed and verified it. Label results `TESTED`, `UNTESTED`, or `FAILED` and report errors with the full message.
- **No placeholders**: No `pass`, `TODO`, or fake mock returns for critical features. Anything mocked must sit behind an explicit interface and be documented.
- **Secrets management**: Never commit secrets. Use gitignored `.env` and `secrets.h`, and keep `.env.example` and `secrets.example.h` current.
- **Environment**: Windows + PowerShell + Python venv. Every command given must work in PowerShell. No paid services required for local development.
- **Phase reporting contract**: At the end of every phase, report:
  1. What was implemented
  2. Files created/modified
  3. How components communicate
  4. Exact PowerShell commands to run and verify
  5. Test results (with full output)
  6. Known limitations
  7. "Awaiting approval for Phase N+1"
- Sections 2 to 8 are saved here in `AGENTS.md` to ensure project persistence across turns.

---

## 3. Architecture
```
ESP32 ──HTTPS REST──▶ Firebase RTDB ◀──Admin SDK listener── FastAPI ──▶ Twin / Control / ML ──▶ MongoDB
  ▲                        │                                     │
  └──── polls commands ────┘                                     └──▶ writes twin state + commands back
React ◀── REST + WebSocket/SSE ── FastAPI
```
- **Wokwi Network**: Wokwi cannot reach localhost, but its `Wokwi-GUEST` WiFi has internet access. Firebase RTDB serves as the device transport. The backend never connects directly to the ESP32.
- **Authentication**: ESP32 authenticates with Firebase Auth (email/password device account) through the Identity Toolkit REST API, caches the `idToken`, and refreshes it before expiry (~1 hour).
- **Environment Support**: Wokwi requires real Firebase (Spark free plan). Mock adapters exist for unit tests and offline backend development only.
- **Pluggable Transports**: A `DeviceTransport` interface defines device communication, with three concrete implementations:
  1. `FirebaseTransport` (live RTDB listener/publisher)
  2. `HttpTransport` (`POST /api/v1/sensors/data`, for tests and Python simulator scripts)
  3. `MockTransport` (deterministic in-memory fixture for unit tests)
- **Frontend Isolation**: The React application reads the digital twin solely through FastAPI. No Firebase credentials or tokens exist in the browser client.
- **Layered Backend**:
  - `api` (routes and HTTP response formatting only)
  - `services` (business logic, orchestration)
  - `digital_twin` (in-memory state representation and synchronization)
  - `control` (arbiter, rules, hysteresis)
  - `ai` (inference, anomaly detection)
  - `database` (repository interfaces and adapters)
  - Every external dependency (Firebase, MongoDB, ML model) sits behind an interface with a real and a mock adapter. The app must start with zero external credentials.
- **Configuration**: All thresholds, timings, and intervals live in `app/core/config.py` with environment variable overrides. No hardcoded magic numbers.
- **Timestamps**: All timestamps are UTC ISO-8601. Both `device_timestamp` and `server_received_at` are tracked. The ESP32 synchronizes time via NTP; if the device clock is invalid (e.g., year < 2024), fall back to server time and flag the reading (`clock_synchronized: false`).

---

## 4. Firebase Data Contract
Each RTDB node has exactly ONE designated writer.
```
/greenhouses/GH_001/
  device/telemetry   ← ESP32 (PUT latest reading)
  device/status      ← ESP32 (heartbeat, firmware version, rssi, uptime)
  commands/current   ← BACKEND {command_id, type, target_angle, created_at, expires_at, status}
  commands/ack       ← ESP32 {command_id, applied_angle, status, acked_at}
  twin/state         ← BACKEND only
  twin/alerts        ← BACKEND only
```

### Telemetry Payload Schema
```json
{
  "greenhouse_id": "GH_001",
  "temperature": 28.5,
  "air_humidity": 65.0,
  "soil_humidity": 55.0,
  "light_intensity": 750,
  "ventilation_angle": 0,
  "last_command_id": null,
  "timestamp": "2026-11-14T10:00:00Z"
}
```
**Physical Units & Calibration**:
- Temperature: °C
- Air Humidity: % RH
- Soil Moisture: % (calibrated mapping from raw 12-bit ADC)
- Light Intensity: approximate Lux (calibrated logarithmic mapping from LDR ADC)
- Ventilation Angle: degrees (0° fully closed to 90° fully open)

### Command Lifecycle
- States: `PENDING → ACKNOWLEDGED | FAILED | EXPIRED`.
- Invariant: Exactly one outstanding command active at a time.
- The digital twin holds `requested_angle` and `confirmed_angle` separately; UI indicates "pending" until the ACK is ingested.

### Security Rules (`firebase/database.rules.json`)
- Strict role-based rules (never open test-mode rules).
- ESP32 authenticated account can write `device/*` and `commands/ack`, and read `commands/current`.
- Admin SDK writes `twin/*` and `commands/current`.
- Browser clients have zero direct access to RTDB.

### Backend Synchronization
- Firebase Admin SDK listeners stream `device/telemetry` and `commands/ack`.
- Deduplication by `timestamp` and `command_id` guarantees idempotent processing.
- Firebase keeps only the latest state; MongoDB persists the full historical time-series.

---

## 5. Firmware Constraints (ESP32 / Wokwi / PlatformIO)
- **Target Hardware**: ESP32 DevKit v1, DHT22, LDR (analog), Potentiometer (soil moisture analog simulation), SG90 Servo.
- **Pin Assignment**:
  - DHT22: GPIO15
  - LDR: GPIO34 (ADC1_CH6)
  - Potentiometer: GPIO35 (ADC1_CH7)
  - SG90 Servo: GPIO18 (PWM)
  - *Constraint*: Use ADC1 only; ADC2 is disabled when ESP32 Wi-Fi is active.
- **Sensor Timings**: DHT22 requires ≥ 2.0 s between read cycles. Handle `NaN` readings gracefully without panic or crashing.
- **Asynchronous Execution**: No blocking `delay()` in the loop. Use non-blocking `millis()` task scheduling. Telemetry published every 5 s (configurable); command polling every 2 to 3 s (configurable).
- **Firmware Architecture**:
  - `sensors`: Acquisition, calibration, moving average smoothing.
  - `actuator`: Servo control, angle limits [0, 90], smooth sweep.
  - `network`: WiFiClientSecure, NTP time client, Firebase REST Auth token caching and auto-refresh (~50 min).
  - `config`: Pin definitions, intervals, threshold defaults.
- **Libraries**: `DHT sensor library`, `ESP32Servo`, `ArduinoJson`, `HTTPClient`, `WiFiClientSecure`.
- **TLS Limitation**: `WiFiClientSecure::setInsecure()` is used specifically in the Wokwi simulation environment due to root certificate bundle memory limitations on simulated ESP32. Documented as a known limitation.
- **Resilience**: Robust backoff and reconnection on Wi-Fi drop or HTTP errors; sensor acquisition continues uninterrupted when offline.
- **Wokwi Project Files**: `diagram.json`, `wokwi.toml`, `platformio.ini`.

---

## 6. Backend Requirements
- **Stack**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, Pandas, NumPy, Scikit-learn, joblib, firebase-admin, PyMongo, pytest, httpx.
- **API Endpoints**:
  - `POST /api/v1/sensors/data` (Direct sensor ingestion via HTTP)
  - `GET /api/v1/greenhouse/state` (Current digital twin state)
  - `GET /api/v1/greenhouse/history` (Historical time series with query params)
  - `GET /api/v1/greenhouse/alerts` (Active and historical alerts)
  - `POST /api/v1/greenhouse/control` (Manual command dispatch)
  - `POST /api/v1/greenhouse/mode` (Operating mode switch)
  - `GET /api/v1/ai/predictions` (Forecasts for +15m / +30m)
  - `GET /api/v1/ai/anomalies` (Outlier detection stream)
  - `POST /api/v1/simulation/scenario` (Sandbox simulation injection)
  - `GET /api/v1/health` (Service health check)
  - `GET /api/v1/greenhouse/stream` (SSE/WebSocket live twin state stream)
- **Digital Twin State Schema**:
  - `temperature`, `air_humidity`, `soil_moisture`, `light_intensity`
  - `ventilation`: `{requested_angle: int, confirmed_angle: int, status: str}`
  - `mode`: `AUTOMATIC` | `MANUAL` | `SIMULATION`
  - `connection_status`: `ONLINE` | `STALE` | `OFFLINE`
  - `last_sync`: ISO-8601 UTC timestamp
  - `active_alerts`: list of active alert objects
  - `predictions`: latest forecasted metrics
- **Control System & Arbiter**:
  - `ControlArbiter` is the sole authority permitted to issue actuator commands.
  - Operating Modes:
    - `AUTOMATIC`: Rule engine executes hysteresis logic.
    - `MANUAL`: Only authenticated operator commands accepted; automatic actuation inhibited.
    - `SIMULATION`: Operates strictly on a deep-copied detached twin state. Structurally prohibited from creating device commands.
  - Hysteresis:
    - Open vent (90°) if `temperature > temp_open` (35 °C).
    - Close vent (0°) if `temperature < temp_close` (28 °C).
    - Maintain current angle in deadband [28 °C, 35 °C].
    - Minimum dwell time between successive actuator state transitions.
  - Stale Data Protection:
    - If `now - last_reading > stale_after_seconds` (30 s), mark `STALE` or `OFFLINE`, trigger alert, suppress automatic control actions.
  - Sanity Boundaries:
    - Out-of-bounds readings (e.g. -40 °C or +80 °C) rejected and trigger `SENSOR_ANOMALY` alert.
  - Alert Lifecycle:
    - Fields: `alert_id`, `type`, `severity`, `sensor`, `description`, `created_at`, `resolved_at`, `status`.
    - Deduplicated and auto-resolved when monitored conditions return to nominal ranges.
- **Machine Learning**:
  - Models: `RandomForestRegressor` (multi-step temperature/humidity), `IsolationForest` (sensor anomaly detection), `RandomForestClassifier` (crop risk index, labels explicitly documented).
  - Feature Engineering: Cyclical hour encoding (sin/cos), lag values (t-1, t-2, t-5), rolling window stats (mean, std), rate of change (delta/dt).
  - Temporal Validation: Chronological time-series split only (e.g., TimeSeriesSplit). No random shuffling or future leakage.
  - Benchmark: Must report MAE, RMSE, R² against a persistence baseline ($y_t = y_{t-1}$).
  - Provenance: Predictions include `model_version`, `trained_on` ("synthetic" | "real" | "mixed"), `sample_count`, `is_synthetic`.
  - In case of missing models or insufficient samples, return `{"status": "insufficient_data"}` or HTTP 503. Never hallucinate predictions.
  - Paths: Training scripts in `ml/training/`, serialized artifacts in `ml/models/`.
- **MongoDB Schema**:
  - Collections: `sensor_readings`, `greenhouse_events`, `control_history`, `predictions`, `simulation_results`.
  - Compound indexes on `(greenhouse_id, timestamp)` for all time-series collections.

---

## 7. Frontend Requirements
- **Stack**: React 18+, Vite, TypeScript, Recharts, Lucide React, Axios, React Router v6, Tailwind CSS.
- **Views**:
  1. Overview (high-level KPI metrics and system summary)
  2. Digital Twin (2D SVG interactive visualization)
  3. Analytics (historical time-series charts with range filters)
  4. AI Predictions (forecast curves, anomaly feed, model provenance)
  5. Equipment Control (manual servo override, mode switcher, command log)
  6. Simulation Lab (isolated scenario sandbox with prominent warning banner)
  7. Alert Center (active alerts, resolution history, ack actions)
- **Digital Twin View**:
  - 2D SVG representing greenhouse cross-section, crop canopy, ventilation louvers, sensor markers, dynamic ventilation angle animation.
  - Driven entirely by a single reactive `twinState` contract.
- **Visual Distinction**: Real measurements vs. AI forecasts clearly demarcated through distinct styling, badges, and provenance tags.
- **Simulation Isolation**: Persistent visual banner: `"SIMULATION MODE: Real hardware isolated"`.
- **Aesthetic**: Modern industrial-agricultural design system, deep neutral slate with emerald/sage accents, high readability, responsive desktop/tablet layout.

---

## 8. Testing, DevOps, Deployment
- **Testing**:
  - Comprehensive pytest suite covering unit, business logic, hysteresis, stale state transitions, simulation isolation, security rules, and API endpoints via httpx `AsyncClient`/`TestClient`.
  - End-to-end integration test: Telemetry ingestion → Twin state updated → Alert raised → Command issued → ACK processed → Twin confirmed state verified.
- **Containers**:
  - Production-ready `Dockerfile` for FastAPI backend (non-root user, slim base).
  - Production `Dockerfile` for Vite React frontend (multi-stage build with Nginx).
  - `docker-compose.yml` orchestrating FastAPI, MongoDB, and React with local environment variables.
- **Continuous Integration**:
  - GitHub Actions pipeline: linting (flake8/ruff/eslint), static typing (mypy/tsc), pytest test run, frontend build, secret scanning with git-secrets/trufflehog.
- **Deployment Strategy**:
  - Backend hosted on an always-on instance (render/fly.io/vps) to maintain Firebase persistent listeners without scale-to-zero disruptions.
  - Frontend hosted on a static edge CDN (Cloudflare Pages/Vercel).
  - MongoDB hosted on MongoDB Atlas (free tier).
  - Secrets injected strictly via host environment variables (never baked into container images).
  - Documented zero-downtime deployment and rollback procedures.
