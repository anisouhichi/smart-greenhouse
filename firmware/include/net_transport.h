#ifndef NET_TRANSPORT_H
#define NET_TRANSPORT_H

#include <Arduino.h>
#include "config.h"
#include "sensors.h"

struct DeviceCommand {
    char commandId[40];
    int targetAngle;
    bool hasCommand;
};

// Connect to WiFi network
bool initWiFi();
bool isWiFiConnected();
void checkWiFiConnection();

// NTP Time Synchronization
void initNTP();
bool getISOTimestamp(char* outBuffer, size_t maxLen);

// Firebase Authentication & Token Refresh
bool authenticateFirebase();
bool checkAndRefreshToken();
const char* getFirebaseIdToken();

// Realtime Database REST Operations
bool sendTelemetry(const SensorData& data, int ventilationAngle, const char* lastCommandId);
bool sendStatusHeartbeat();
bool pollPendingCommand(DeviceCommand& outCmd);
bool sendCommandAck(const char* commandId, int appliedAngle, const char* status);

#endif // NET_TRANSPORT_H
