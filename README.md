# Smart Greenhouse AIoT Digital Twin

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?style=flat&logo=FastAPI&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063.svg?style=flat&logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> An end-to-end cyber-physical Digital Twin for agricultural microclimates, featuring ESP32 edge actuation, Firebase RTDB transport, autonomous hysteresis control arbiters, machine learning predictive modeling, and an industrial React dashboard.

---

## Architecture at a Glance

```
ESP32 (Wokwi) ──HTTPS REST──▶ Firebase RTDB ◀──Admin SDK listener── FastAPI ──▶ Twin / Control / ML ──▶ MongoDB
     ▲                               │                                     │
     └──────── polls commands ───────┘                                     └──▶ writes twin state + commands
React Dashboard ◀──────── REST + WebSocket/SSE ─────── FastAPI
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full architectural specifications, Mermaid sequence diagrams, quota calculations, and communication protocols.

---

## Quickstart (Local Backend Development)

### 1. Prerequisites
- Python 3.11+
- Node.js LTS (v18+ or v20+)
- PowerShell (Windows)

### 2. Virtual Environment Setup
```powershell
# Create Python virtual environment
py -m venv .venv

# Activate environment
.\.venv\Scripts\Activate.ps1

# Install core and testing dependencies
pip install -r backend/requirements.txt
```

### 3. Run Automated Tests
```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```

### 4. Run the API Locally
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```
Open your browser at `http://localhost:8000/docs` to explore interactive Swagger OpenAPI documentation.

---

## Delivery Phases

The project follows a 12-phase delivery roadmap. See [docs/PHASES.md](docs/PHASES.md) for detailed deliverables and acceptance criteria.
