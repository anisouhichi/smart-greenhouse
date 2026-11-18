# Concept Note: Firebase Realtime Database Security & Single-Writer Pattern

## 1. Context & Educational Motivation
In cyber-physical IoT systems, the database often acts as an asynchronous messaging bus between edge microcontrollers (ESP32) and cloud backends.
Without strict security rules, any device holding a generic database secret or connection string could:
1. Overwrite control commands (`/commands/current`), hijacking physical actuators.
2. Falsify digital twin states (`/twin/state`), misleading human operators and automated supervision.
3. Inject bogus telemetry for other greenhouse nodes.

To prevent this, our architecture enforces the **Single-Writer Principle** at the database layer.

---

## 2. The Single-Writer Architecture
In a multi-tier IoT system, each database leaf node must have **exactly one designated authoritative writer**:

```
Node Path                               Writer (Authoritative)  Readers
-----------------------------------------------------------------------------------------
/greenhouses/{id}/device/telemetry      ESP32 (Device User)     FastAPI Backend
/greenhouses/{id}/device/status         ESP32 (Device User)     FastAPI Backend
/greenhouses/{id}/commands/current      FastAPI (Admin SDK)     ESP32 (Device User)
/greenhouses/{id}/commands/ack          ESP32 (Device User)     FastAPI Backend
/greenhouses/{id}/twin/state            FastAPI (Admin SDK)     Dashboard / API clients
/greenhouses/{id}/twin/alerts           FastAPI (Admin SDK)     Dashboard / API clients
```

### Why is this crucial?
- **State Integrity**: The ESP32 cannot forge digital twin state or alter its own command queues. If the physical firmware is compromised or injected with buggy code, the damage is restricted to `/device/*` and `/commands/ack`.
- **Command Disambiguation**: The backend is the sole authority issuing actuator movements. There is zero risk of competing command writers or race conditions.

---

## 3. How Security Rules Enforce This Model

Firebase Realtime Database uses declarative JSON rules evaluated at query/write time.

```json
{
  "rules": {
    ".read": false,
    ".write": false,
    "greenhouses": {
      "$greenhouse_id": {
        "device": {
          "telemetry": {
            ".read": "auth != null",
            ".write": "auth != null"
          }
        },
        "commands": {
          "current": {
            ".read": "auth != null",
            ".write": "auth != null && auth.token.admin === true"
          }
        },
        "twin": {
          ".read": "auth != null",
          ".write": "auth != null && auth.token.admin === true"
        }
      }
    }
  }
}
```

### Rule Evaluation Mechanics:
1. **Unauthenticated Access (`auth == null`)**:
   - The root rules default to `.read: false` and `.write: false`.
   - Any HTTP request lacking a valid Firebase ID token or authorization header is immediately rejected with `401 Unauthorized` or `403 Permission Denied`.
2. **Device User (`auth != null`, but `auth.token.admin` is undefined)**:
   - Writing to `device/telemetry`: Evaluates `auth != null` $\rightarrow$ **ALLOWED**.
   - Writing to `commands/current`: Evaluates `auth != null && auth.token.admin === true` $\rightarrow$ **DENIED**.
   - Writing to `twin/state`: Evaluates `auth != null && auth.token.admin === true` $\rightarrow$ **DENIED**.
   - Reading `commands/current`: Evaluates `auth != null` $\rightarrow$ **ALLOWED**.
3. **Backend Admin SDK**:
   - The Firebase Admin SDK initializes with an asymmetric Service Account private key (`serviceAccountKey.json`).
   - In Firebase RTDB, the Admin SDK operates with administrative bypass authority (or with an admin token claim), allowing it to write to `commands/current` and `twin/*` while enforcing the rules on all non-admin clients.

---

## 4. Device Token Lifecycle on ESP32 (Wokwi)

The ESP32 does not use heavy Node.js or Python SDKs. It interacts with Firebase using lightweight HTTPS REST:

```
ESP32                                 Firebase Identity Toolkit API
  │                                                │
  │── 1. POST /accounts:signInWithPassword ───────▶│ (email + password)
  │◀── 2. Returns { idToken, refreshToken, exp } ──│ (idToken expires in 3600s)
  │                                                │
  ▼                                                ▼
ESP32                                 Firebase RTDB REST API
  │                                                │
  │── 3. PUT /greenhouses/GH_001/device/telemetry ─▶│ (Header: auth=idToken)
  │◀── 4. 200 OK (Data persisted) ─────────────────│
  │                                                │
  ▼ (after ~50 minutes)                            ▼
ESP32                                 Firebase Secure Token API
  │                                                │
  │── 5. POST /token?grant_type=refresh_token ────▶│
  │◀── 6. Returns fresh idToken ───────────────────│
```

This ensures our simulated or real hardware operates securely, automatically refreshes credentials, and never leaks administrative rights.
