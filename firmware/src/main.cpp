#include <Arduino.h>
#include "config.h"
#include "sensors.h"
#include "actuator.h"
#include "net_transport.h"

// Task scheduling timestamps (asynchronous cooperative multitasking)
static unsigned long lastTelemetryTime = 0;
static unsigned long lastCommandPollTime = 0;
static unsigned long lastHeartbeatTime = 0;

// Command tracking state machine
static char activeCommandId[40] = {0};
static bool hasPendingAck = false;

void setup() {
    Serial.begin(115200);
    delay(1000); // Small initial pause for serial stability on boot
    
    Serial.println("\n========================================================");
    Serial.println("  SMART GREENHOUSE AIoT EDGE FIRMWARE - ESP32 DEVKIT v1");
    Serial.printf("  Greenhouse ID: %s | Firmware Version: %s\n", GREENHOUSE_ID, FIRMWARE_VERSION);
    Serial.println("========================================================");

    // Initialize physical peripherals
    initSensors();
    initActuator();

    // Initialize network stack
    if (initWiFi()) {
        initNTP();
        authenticateFirebase();
    } else {
        Serial.println("[BOOT] Network not ready. Will retry in background loop.");
    }
}

void loop() {
    unsigned long now = millis();

    // 1. Asynchronous continuous sensor acquisition and filtering
    updateSensors();

    // 2. Smooth actuator servo transition loop
    updateActuator();

    // 3. Acknowledge completed actuator transition
    if (hasPendingAck && !isActuatorBusy()) {
        int appliedAngle = getCurrentVentilationAngle();
        if (sendCommandAck(activeCommandId, appliedAngle, "ACKNOWLEDGED")) {
            hasPendingAck = false;
        }
    }

    // 4. Command Polling Loop (every COMMAND_POLL_INTERVAL_MS ~2.5s)
    if (now - lastCommandPollTime >= COMMAND_POLL_INTERVAL_MS) {
        lastCommandPollTime = now;
        
        checkWiFiConnection();
        checkAndRefreshToken();

        DeviceCommand incomingCmd;
        if (pollPendingCommand(incomingCmd)) {
            strncpy(activeCommandId, incomingCmd.commandId, sizeof(activeCommandId) - 1);
            setVentilationAngle(incomingCmd.targetAngle);
            hasPendingAck = true;
        }
    }

    // 5. Telemetry Publishing Loop (every TELEMETRY_INTERVAL_MS ~5.0s)
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryTime = now;
        
        const SensorData& data = getLatestSensorData();
        int currentAngle = getCurrentVentilationAngle();
        sendTelemetry(data, currentAngle, activeCommandId);
    }

    // 6. Device Heartbeat / Diagnostics (every STATUS_HEARTBEAT_MS ~30s)
    if (now - lastHeartbeatTime >= STATUS_HEARTBEAT_MS) {
        lastHeartbeatTime = now;
        sendStatusHeartbeat();
    }

    // Yield CPU to maintain ESP32 RTOS background watchdog & Wi-Fi stack
    yield();
}
