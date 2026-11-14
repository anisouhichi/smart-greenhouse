# Smart Greenhouse Digital Twin - System Architecture

## 1. Overview & Architectural Vision
The Smart Greenhouse Digital Twin is an end-to-end AIoT cyber-physical system. It bridges physical (and simulated) environmental sensors and actuators on an ESP32 micro-controller to a real-time reactive software twin hosted in FastAPI, with dual database persistence (Firebase RTDB + MongoDB), Scikit-Learn predictive modeling, and an industrial-grade React dashboard.

---

## 2. Component Diagram

```mermaid
graph TD
    subgraph Edge ["Edge Tier (Physical / Simulation)"]
        Sensors["DHT22, LDR, Soil Potentiometer"] --> ESP32["ESP32 Microcontroller (Wokwi)"]
        ESP32 --> Servo["SG90 Servo (Ventilation)"]
    end

    subgraph FirebaseCloud ["Device Transport Tier (Firebase RTDB)"]
        RTDB_Tel["/device/telemetry"]
        RTDB_Status["/device/status"]
        RTDB_Cmd["/commands/current"]
        RTDB_Ack["/commands/ack"]
        RTDB_Twin["/twin/state & /twin/alerts"]
    end

    subgraph BackendTier ["Cloud & Backend Core (FastAPI)"]
        AdminListener["Firebase Admin SDK Listener<br/>(Deduplication Engine)"]
        TwinService["Digital Twin State Engine"]
        ControlArbiter["Control Arbiter & Hysteresis Engine"]
        AIService["AI Inference & Anomaly Detection"]
        APIRoutes["FastAPI REST & SSE / WS Endpoints"]
        DeviceTransport["DeviceTransport Layer<br/>(Firebase / HTTP / Mock)"]
    end

    subgraph StorageTier ["Persistence Tier"]
        MongoDB[("MongoDB Time-Series & Events<br/>(Historical Archive)")]
    end

    subgraph PresentationTier ["User Interface (React + Vite)"]
        Dashboard["React Digital Twin Dashboard<br/>(2D SVG, Analytics, Controls)"]
    end

    %% Edge to Firebase
    ESP32 -- "HTTPS REST PUT (every 5s)" --> RTDB_Tel
    ESP32 -- "HTTPS REST PUT (heartbeat)" --> RTDB_Status
    ESP32 -- "HTTPS REST GET (poll 2-3s)" --> RTDB_Cmd
    ESP32 -- "HTTPS REST PUT" --> RTDB_Ack

    %% Firebase to Backend
    RTDB_Tel -. "Real-time Push Stream" .-> AdminListener
    RTDB_Ack -. "Real-time Push Stream" .-> AdminListener
    AdminListener --> DeviceTransport
    DeviceTransport --> TwinService
    TwinService --> ControlArbiter
    ControlArbiter -- "Write New Command" --> RTDB_Cmd
    TwinService -- "Mirror State & Alerts" --> RTDB_Twin

    %% Backend to AI & Storage
    TwinService --> AIService
    TwinService -- "Audit logs & readings" --> MongoDB
    ControlArbiter -- "Command history" --> MongoDB
    AIService -- "Predictions log" --> MongoDB

    %% Backend to UI
    APIRoutes -- "REST Queries (History, Config, Modes)" --> Dashboard
    APIRoutes -- "Live State SSE / WebSocket" --> Dashboard
    Dashboard -- "Manual Commands & Modes" --> APIRoutes
```

---

## 3. Telemetry, Control & ACK Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant ESP as ESP32 (Wokwi)
    participant FB as Firebase RTDB
    participant BE as FastAPI Backend
    participant DB as MongoDB
    participant UI as React Dashboard

    %% Telemetry Loop
    rect rgb(240, 248, 255)
    Note over ESP,BE: 1. Telemetry Ingestion Cycle (Every 5s)
    ESP->>ESP: Read DHT22, LDR, Soil ADC
    ESP->>FB: HTTPS PUT /device/telemetry {T=38°C, H=45%, ...}
    FB-->>BE: Admin SDK Stream Event (device/telemetry)
    BE->>BE: Deduplicate (by timestamp & hash)
    BE->>BE: Update Digital Twin In-Memory State
    BE->>DB: Persist raw reading to sensor_readings
    BE->>UI: SSE / WS Broadcast (temperature: 38°C, state: WARNING)
    end

    %% Automatic Decision
    rect rgb(255, 250, 240)
    Note over BE,FB: 2. Autonomous Control Evaluation
    BE->>BE: ControlArbiter evaluates Hysteresis (38°C > temp_open 35°C)
    BE->>BE: Mode is AUTOMATIC; Generate Command (target_angle=90°)
    BE->>BE: Twin sets requested_angle=90°, status="PENDING"
    BE->>FB: PUT /commands/current {command_id: "CMD_101", angle: 90}
    BE->>FB: PUT /twin/state (requested_angle=90, confirmed_angle=0)
    BE->>DB: Log command into control_history
    BE->>UI: Push Twin Update (Vent: 90° PENDING)
    end

    %% Command Polling & Actuation
    rect rgb(240, 255, 240)
    Note over ESP,UI: 3. Command Execution & Acknowledgment
    ESP->>FB: HTTPS GET /commands/current (every 2.5s)
    FB-->>ESP: Return {command_id: "CMD_101", angle: 90}
    ESP->>ESP: Verify command_id != last_command_id
    ESP->>ESP: SG90 Servo sweeps to 90°
    ESP->>FB: HTTPS PUT /commands/ack {command_id: "CMD_101", applied_angle: 90, status: "ACK"}
    FB-->>BE: Admin SDK Stream Event (commands/ack)
    BE->>BE: Match command_id, verify status
    BE->>BE: Twin sets confirmed_angle=90°, status="ACKNOWLEDGED"
    BE->>FB: PUT /twin/state (confirmed_angle=90, status="ACKNOWLEDGED")
    BE->>DB: Update command status in control_history
    BE->>UI: Push Twin Update (Vent: 90° CONFIRMED)
    end
```

---

## 4. Protocol & Transport Trade-Offs

| Communication Link | Protocol Choice | Alternative Considered | Rationale & Trade-offs |
| :--- | :--- | :--- | :--- |
| **ESP32 ⇄ Firebase** | **HTTPS REST (Polling commands, PUT telemetry)** | MQTT / WebSocket | **Why**: Wokwi's virtual ESP32 runs behind an isolated NAT (`Wokwi-GUEST`). Direct socket connections to localhost are impossible. Firebase RTDB provides a public, TLS-enabled REST API requiring no broker setup. <br/>**Trade-off**: REST polling introduces 2-3 s latency for actuator commands compared to instant MQTT push, but eliminates persistent socket maintenance and TLS renegotiation crashes on ESP32 in simulation. |
| **Backend ⇄ Firebase** | **Firebase Admin SDK (Event Stream / SSE)** | Periodic REST Polling | **Why**: Admin SDK establishes a single persistent multiplexed HTTP/2 or gRPC connection, streaming node mutations instantaneously with sub-100ms backend notification. Zero polling load on the backend. |
| **Browser ⇄ FastAPI** | **REST + Server-Sent Events (SSE)** | Raw WebSockets / Direct Firebase Client SDK | **Why**: Direct Firebase SDK in the browser violates credential isolation (device tokens or project keys exposed). SSE provides lightweight, unidirectional real-time twin streaming with automatic reconnection, HTTP/2 multiplexing, and zero WebSocket framing overhead. REST handles command mutation queries. |
| **Firebase vs. MongoDB** | **Dual Storage Architecture** | Single Database | **Why**: <br/>- **Firebase RTDB**: Serves strictly as the ephemeral device-to-backend transport bus and transient state mirror (< 1 KB per greenhouse). It has strict storage limits on free plans.<br/>- **MongoDB**: Serves as the authoritative long-term time-series and event repository with compound indexing on `(greenhouse_id, timestamp)`, aggregation pipelines, and training dataset extraction. |

---

## 5. Firebase Realtime Database: Spark Plan Limits & Latency

### Spark Plan Quotas (Free Tier)
- **Simultaneous Connections**: 100 simultaneous connections.
- **Data Stored**: 1 GB total.
- **Data Downloaded**: 10 GB / month.
- **Write Operations Rate**: Approximately 1,000 writes/second (soft limit).

### Bandwidth Calculation & Safety Margins
- Telemetry payload size: ~250 bytes.
- Interval: 5 seconds = 12 writes/minute = 720 writes/hour = 17,280 writes/day.
- Daily upload bandwidth: $17,280 \times 250 \text{ B} \approx 4.32 \text{ MB/day} \approx 130 \text{ MB/month}$.
- Command polling: Every 2.5s = 24 reads/minute. When empty, Firebase returns `null` (~30 bytes).
- Total monthly bandwidth consumed is well below 1.5% of the 10 GB Spark allowance.

### Latency Profile
- ESP32 HTTPS REST PUT latency: 300 ms – 700 ms (including TLS round trip).
- Firebase Admin SDK listener trigger latency: 50 ms – 150 ms.
- Total loop latency (sensor event to twin ingestion): ~500 ms – 900 ms.
- Total command actuation latency: Telemetry trigger (700 ms) + Backend decision (10 ms) + ESP32 poll interval (average 1.25 s) + Servo movement (400 ms) $\approx$ **2.3 s to 3.5 s**. This is fully acceptable for greenhouse thermal inertia.

---

## 6. Backend Listener Deduplication Strategy

The Firebase Admin SDK fires listeners on connection, reconnection, and node updates. To prevent duplicate processing:
1. **Timestamp Sliding Window**: Every incoming telemetry reading contains an ISO-8601 UTC timestamp. The backend maintains an in-memory cache of the latest processed `device_timestamp` per greenhouse.
2. **Payload Hash Check**: If a payload arrives with an identical timestamp or MD5 hash of the sensor vector, the event is immediately discarded as duplicate.
3. **Idempotent Command ACKs**: Acknowledgment processing checks the `command_id`. If `command_id` is already marked `ACKNOWLEDGED` in the digital twin and control history, subsequent duplicate stream events are safely ignored.

---

## 7. Wokwi & ESP32 Constraints and Mitigation Strategies

| Constraint / Limitation | Impact | Architectural Mitigation |
| :--- | :--- | :--- |
| **No Inbound Networking** | Backend cannot call ESP32 directly via HTTP or CoAP. | Firebase RTDB used as a public intermediary message bus; ESP32 always initiates outbound HTTPS requests. |
| **ADC2 WiFi Conflict** | Using ADC2 pins (GPIO 0, 2, 4, 12, 13, 14, 15, 25, 26, 27) fails when Wi-Fi is active. | All analog inputs assigned strictly to ADC1: GPIO34 (LDR), GPIO35 (Soil Potentiometer). |
| **DHT22 Sampling Speed** | Polling faster than 2.0 s causes sensor freeze or `NaN` outputs. | Non-blocking `millis()` task scheduling enforces a strict 2.5 s minimum read interval. Robust `isnan()` guards with error counters. |
| **TLS Certificate Bundle Memory** | ESP32 heap exhaustion when validating heavy Google root CA certificates in simulation. | `client.setInsecure()` enabled exclusively in simulation mode. Fully documented in code and risk registers. |
| **Simulated Wi-Fi Jitter** | Transient packet drop or DNS failure on `Wokwi-GUEST`. | Exponential backoff retry loop; sensor monitoring runs continuously even if networking is momentarily offline. |

---

## 8. Directory Structure & Component Organization

```
smart-greenhouse/
├── .env.example                     # Environment template (ports, credentials, flags)
├── .gitignore                       # Git exclusions (secrets, logs, venv, caches)
├── AGENTS.md                        # Master project guidelines & engineering constraints
├── README.md                        # Project landing page and quickstart
├── docker-compose.yml               # Container orchestration (FastAPI + Mongo + React)
│
├── firmware/                        # ESP32 PlatformIO Project (Wokwi Compatible)
│   ├── platformio.ini               # PlatformIO board & library configuration
│   ├── diagram.json                 # Wokwi visual schematic & wiring
│   ├── wokwi.toml                   # Wokwi CLI & extension config
│   ├── include/
│   │   ├── config.h                 # Pinouts, intervals, threshold defaults
│   │   └── secrets.example.h        # Wi-Fi SSID, Firebase URL, Auth credentials template
│   └── src/
│       ├── main.cpp                 # Non-blocking scheduler & setup
│       ├── sensors.cpp              # DHT22, LDR, Potentiometer acquisition & calibration
│       ├── actuator.cpp             # SG90 servo PWM control & rate limiting
│       └── network.cpp              # Wi-Fi, NTP sync, Firebase Auth REST & token refresh
│
├── firebase/                        # Firebase Realtime Database Security & Specs
│   ├── database.rules.json          # Production security rules with role enforcement
│   └── serviceAccountKey.example.json # Service account template for Admin SDK
│
├── backend/                         # FastAPI Digital Twin & AI Core
│   ├── Dockerfile                   # Python 3.11 slim container
│   ├── pyproject.toml               # Python project specifications and tool config
│   ├── requirements.txt             # Production & test dependencies
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI initialization, lifespan events, CORS
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py            # Pydantic BaseSettings, env parsing, thresholds
│   │   │   └── logging.py           # Structured JSON/console logger
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── router.py        # Route aggregation
│   │   │       └── endpoints/
│   │   │           ├── health.py    # GET /health
│   │   │           ├── sensors.py   # POST /sensors/data
│   │   │           ├── greenhouse.py# State, history, alerts, control, mode, stream
│   │   │           ├── ai.py        # Forecasts & anomalies
│   │   │           └── simulation.py# Scenario injection
│   │   ├── schemas/                 # Pydantic v2 validation contracts
│   │   │   ├── __init__.py
│   │   │   ├── telemetry.py
│   │   │   ├── twin.py
│   │   │   ├── control.py
│   │   │   ├── alert.py
│   │   │   └── ai.py
│   │   ├── digital_twin/            # Digital twin in-memory reactive state
│   │   │   ├── __init__.py
│   │   │   └── twin_state.py
│   │   ├── control/                 # Autonomous control engine
│   │   │   ├── __init__.py
│   │   │   ├── arbiter.py           # ControlArbiter & mode gatekeeper
│   │   │   └── hysteresis.py        # Thermal ventilation rules
│   │   ├── services/                # Business services
│   │   │   ├── __init__.py
│   │   │   ├── alert_service.py
│   │   │   └── transport_service.py # DeviceTransport orchestrator
│   │   ├── database/                # Storage interfaces & adapters
│   │   │   ├── __init__.py
│   │   │   ├── interfaces.py        # DeviceTransport, TelemetryRepository protocols
│   │   │   ├── mongo.py             # PyMongo adapter with indexes
│   │   │   ├── firebase_adapter.py  # Admin SDK listener and publisher
│   │   │   └── mock_adapter.py      # In-memory test adapters
│   │   └── ai/                      # ML inference runtime
│   │       ├── __init__.py
│   │       ├── predictor.py
│   │       └── anomaly.py
│   └── tests/                       # Pytest test suite
│       ├── __init__.py
│       ├── conftest.py              # Fixtures, test client, mock transport
│       ├── unit/
│       │   ├── test_config.py
│       │   ├── test_schemas.py
│       │   ├── test_hysteresis.py
│       │   └── test_arbiter.py
│       └── integration/
│           ├── test_health.py
│           ├── test_sensor_ingestion.py
│           └── test_twin_lifecycle.py
│
├── frontend/                        # React + Vite Dashboard
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── tailwind.config.js
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── assets/
│   │   ├── components/              # Reusable UI & Twin 2D SVG
│   │   │   ├── twin/Greenhouse2D.tsx
│   │   │   ├── common/
│   │   │   └── layout/
│   │   ├── pages/                   # 7 Dashboard views
│   │   │   ├── Overview.tsx
│   │   │   ├── DigitalTwinView.tsx
│   │   │   ├── Analytics.tsx
│   │   │   ├── AIPredictions.tsx
│   │   │   ├── EquipmentControl.tsx
│   │   │   ├── SimulationLab.tsx
│   │   │   └── AlertCenter.tsx
│   │   ├── services/                # API client (Axios & SSE stream)
│   │   └── types/                   # TypeScript interfaces matching Pydantic schemas
│
├── ml/                              # Machine Learning Pipeline
│   ├── synthetic/
│   │   └── generator.py             # Realistic greenhouse microclimate data synthesis
│   ├── training/
│   │   ├── train_regressor.py       # TimeSeriesSplit training for temperature & humidity
│   │   └── train_anomaly.py         # IsolationForest training
│   ├── models/                      # Serialized joblib models & metadata.json
│   └── notebooks/                   # EDA & evaluation notebooks
│
└── docs/                            # Architectural & Educational Documentation
    ├── ARCHITECTURE.md              # This document
    ├── PHASES.md                    # Roadmap across all 12 phases
    └── learning/                    # Engineering notes (hysteresis, time series, etc.)
```

---

## 9. Risk Matrix & Mitigations

| Risk | Severity | Likelihood | Technical Mitigation |
| :--- | :--- | :--- | :--- |
| **Firebase Token Expiry on ESP32** | High | High | ESP32 stores `idToken` issuance timestamp; executes a refresh request to Identity Toolkit REST API every 50 minutes (before the 60-minute token expiration). |
| **Simulated TLS Overhead** | Medium | High | `setInsecure()` bypasses TLS chain verification in Wokwi simulation. The REST endpoint URL and payload remain strictly defined. |
| **RTDB Spark Quota Exhaustion** | High | Low | Telemetry throttled to 5 s per node; command polling throttled to 2.5 s. Payload minimized to essential keys. Estimated usage is < 2% of free allowance. |
| **Listener Stalls / Scale-to-Zero** | High | Medium | Production backend deployment mandates an always-on host (no serverless scale-to-zero) with watchdog heartbeat. |
| **Actuator Thrashing (Chatter)** | Medium | Medium | Hysteresis deadband between 28 °C and 35 °C combined with a configurable dwell timer (`min_command_interval_seconds = 15`) prevents rapid servo cycling. |
