# Wokwi ESP32 Simulation Guide: Sensors, Actuators & Firebase REST

This guide walks you through compiling the ESP32 firmware, starting the simulation in Wokwi, and verifying the end-to-end data flow with Firebase Realtime Database without needing physical hardware.

---

## 1. Virtual Circuit Schematic (`diagram.json`)

```
                  +-----------------------------------+
                  |         ESP32 DevKit v1           |
                  |                                   |
[DHT22 Data] ---->| GPIO 15 (Digital IO)              |
[LDR Analog] ---->| GPIO 34 (ADC1_CH6)                |
[Soil Pot]   ---->| GPIO 35 (ADC1_CH7)                |
[SG90 PWM]   <----| GPIO 18 (PWM Actuator)            |
                  |                                   |
                  | 3V3 / 5V / GND (Power Rails)      |
                  +-----------------------------------+
```

### Safety Constraint:
- Analog pins are strictly connected to **ADC1** (GPIO 34 and GPIO 35). ADC2 pins are internally disabled on ESP32 whenever the Wi-Fi peripheral is operational.

---

## 2. Compilation with PlatformIO
Open PowerShell in the project root:

```powershell
# Compile the firmware binary and ELF
.\.venv\Scripts\pio.exe run -d firmware
```
This generates:
- `firmware/.pio/build/esp32dev/firmware.bin`
- `firmware/.pio/build/esp32dev/firmware.elf`

---

## 3. Running the Simulation in VS Code / Wokwi Extension

1. Ensure the **Wokwi Simulator** extension is installed in VS Code (`wokwi.wokwi-vscode`).
2. Open `firmware/diagram.json` in VS Code.
3. Press `F1` (or `Ctrl+Shift+P`) and type:
   ```
   Wokwi: Start Simulator
   ```
4. The virtual ESP32 DevKit v1 board, DHT22, Potentiometer, LDR, and SG90 servo will appear on your screen.

---

## 4. Verification Scenarios (Acceptance Gate for Phase 3)

### A. Automatic Wi-Fi & Firebase Auth
1. Observe the Serial Monitor:
   ```text
   [WIFI] Connecting to SSID: Wokwi-GUEST
   [WIFI] Connected! IP Address: 10.0.x.x
   [NTP] Synchronized: 2026-11-30 12:00:00 UTC
   [AUTH] Authenticating with Firebase Identity Toolkit...
   [AUTH] Successfully authenticated! Obtained idToken.
   ```
2. The ESP32 authenticates via email/password, caches the token, and begins asynchronous task loops.

### B. Interactive Sensor Telemetry
1. Click on the **DHT22 sensor** in Wokwi.
2. Drag the temperature slider to **38.0°C** and humidity to **45%**.
3. In the Serial Monitor, observe:
   ```text
   [TELEMETRY] Sent: T=38.0°C, H=45.0%, Soil=55.0%, Lux=850, Vent=0°
   ```
4. In the **Firebase Realtime Database Console**, check `/greenhouses/GH_001/device/telemetry`:
   The values update instantly to reflect the slider!

### C. Soil Moisture Potentiometer
1. Click on the **Potentiometer** dial and turn it clockwise/counter-clockwise.
2. The calibrated soil moisture percentage updates in the next telemetry packet.

### D. Manual Command Execution & Servo Actuation
To verify that the ESP32 polls and executes commands (without any backend running):
1. In the **Firebase Console**, navigate to `/greenhouses/GH_001/commands/current`.
2. Add or update the node with this JSON:
   ```json
   {
     "command_id": "CMD_MANUAL_001",
     "type": "SET_VENTILATION_ANGLE",
     "target_angle": 90,
     "created_at": "2026-11-30T12:00:00Z",
     "status": "PENDING"
   }
   ```
3. Within 2.5 seconds, the ESP32 polls the command:
   ```text
   [COMMAND] Ingested new command: ID=CMD_MANUAL_001, TargetAngle=90°
   [ACTUATOR] Setting target angle to 90° (Current: 0°)
   ```
4. Watch the **SG90 servo horn** in Wokwi smoothly sweep from 0° to 90°!
5. Once the angle is reached, the ESP32 automatically writes the acknowledgment to `/greenhouses/GH_001/commands/ack`:
   ```json
   {
     "command_id": "CMD_MANUAL_001",
     "applied_angle": 90,
     "status": "ACKNOWLEDGED",
     "acked_at": "2026-11-30T12:00:02Z"
   }
   ```
