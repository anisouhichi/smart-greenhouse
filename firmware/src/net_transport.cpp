#include "net_transport.h"
#include "secrets.h"
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <time.h>

// Cached Firebase Auth tokens
static char idToken[1024] = {0};
static char refreshToken[512] = {0};
static unsigned long tokenIssuedAtMs = 0;
static bool isAuthenticated = false;

// Last processed command ID to avoid re-executing
static char lastProcessedCommandId[40] = {0};

bool initWiFi() {
    Serial.printf("[WIFI] Connecting to SSID: %s\n", WIFI_SSID);
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    
    unsigned long startAttempt = millis();
    // Allow up to 10 seconds for initial connection
    while (WiFi.status() != WL_CONNECTED && millis() - startAttempt < 10000) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("[WIFI] Connected! IP Address: %s, RSSI: %d dBm\n", 
                      WiFi.localIP().toString().c_str(), WiFi.RSSI());
        return true;
    } else {
        Serial.println("[WIFI] Connection failed or timed out. Operating in offline buffer mode.");
        return false;
    }
}

bool isWiFiConnected() {
    return WiFi.status() == WL_CONNECTED;
}

void checkWiFiConnection() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("[WIFI] Connection dropped! Attempting non-blocking reconnect...");
        WiFi.reconnect();
    }
}

void initNTP() {
    Serial.println("[NTP] Initializing NTP time synchronization...");
    configTime(GMT_OFFSET_SEC, DAYLIGHT_OFFSET_SEC, NTP_SERVER_1, NTP_SERVER_2);
    
    // Quick verify of time acquisition
    struct tm timeinfo;
    if (getLocalTime(&timeinfo, 3000)) {
        Serial.printf("[NTP] Synchronized: %04d-%02d-%02d %02d:%02d:%02d UTC\n",
                      timeinfo.tm_year + 1900, timeinfo.tm_mon + 1, timeinfo.tm_mday,
                      timeinfo.tm_hour, timeinfo.tm_min, timeinfo.tm_sec);
    } else {
        Serial.println("[NTP] Warning: Initial NTP sync timed out. Will retry in background.");
    }
}

bool getISOTimestamp(char* outBuffer, size_t maxLen) {
    struct tm timeinfo;
    if (!getLocalTime(&timeinfo, 500)) {
        // Fallback placeholder timestamp if clock not synced yet
        snprintf(outBuffer, maxLen, "1970-01-01T00:00:00Z");
        return false;
    }
    
    // Check if time is plausible (year >= 2024)
    if (timeinfo.tm_year + 1900 < 2024) {
        snprintf(outBuffer, maxLen, "1970-01-01T00:00:00Z");
        return false;
    }

    strftime(outBuffer, maxLen, "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
    return true;
}

bool authenticateFirebase() {
    if (!isWiFiConnected()) {
        return false;
    }

    Serial.println("[AUTH] Authenticating with Firebase Identity Toolkit...");
    WiFiClientSecure client;
    client.setInsecure(); // Required for Wokwi simulation due to ESP32 root cert memory limits

    HTTPClient http;
    String url = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=";
    url += FIREBASE_API_KEY;

    if (!http.begin(client, url)) {
        Serial.println("[AUTH] Unable to begin HTTP client connection.");
        return false;
    }

    http.addHeader("Content-Type", "application/json");

    JsonDocument requestDoc;
    requestDoc["email"] = DEVICE_EMAIL;
    requestDoc["password"] = DEVICE_PASSWORD;
    requestDoc["returnSecureToken"] = true;

    String requestBody;
    serializeJson(requestDoc, requestBody);

    int httpCode = http.POST(requestBody);
    if (httpCode == HTTP_CODE_OK) {
        String response = http.getString();
        JsonDocument responseDoc;
        DeserializationError err = deserializeJson(responseDoc, response);
        if (!err) {
            const char* token = responseDoc["idToken"];
            const char* rToken = responseDoc["refreshToken"];
            if (token) {
                strncpy(idToken, token, sizeof(idToken) - 1);
                if (rToken) {
                    strncpy(refreshToken, rToken, sizeof(refreshToken) - 1);
                }
                tokenIssuedAtMs = millis();
                isAuthenticated = true;
                Serial.println("[AUTH] Successfully authenticated! Obtained idToken.");
                http.end();
                return true;
            }
        }
    } else {
        Serial.printf("[AUTH] Auth request failed. HTTP %d: %s\n", httpCode, http.getString().c_str());
    }

    http.end();
    return false;
}

bool checkAndRefreshToken() {
    if (!isAuthenticated || (millis() - tokenIssuedAtMs >= TOKEN_REFRESH_INTERVAL_MS)) {
        Serial.println("[AUTH] Token expired or approaching 1-hour expiry. Refreshing...");
        return authenticateFirebase();
    }
    return true;
}

const char* getFirebaseIdToken() {
    return idToken;
}

bool sendTelemetry(const SensorData& data, int ventilationAngle, const char* lastCommandId) {
    if (!isWiFiConnected() || !isAuthenticated) {
        return false;
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;
    String url = String(FIREBASE_HOST) + "/greenhouses/" + GREENHOUSE_ID + "/device/telemetry.json?auth=" + idToken;

    if (!http.begin(client, url)) {
        return false;
    }
    http.addHeader("Content-Type", "application/json");

    char isoTime[30];
    getISOTimestamp(isoTime, sizeof(isoTime));

    JsonDocument doc;
    doc["greenhouse_id"] = GREENHOUSE_ID;
    doc["temperature"] = round(data.temperature * 10.0f) / 10.0f;
    doc["air_humidity"] = round(data.air_humidity * 10.0f) / 10.0f;
    doc["soil_humidity"] = round(data.soil_humidity * 10.0f) / 10.0f;
    doc["light_intensity"] = round(data.light_intensity);
    doc["ventilation_angle"] = ventilationAngle;
    
    if (lastCommandId && strlen(lastCommandId) > 0) {
        doc["last_command_id"] = lastCommandId;
    } else {
        doc["last_command_id"] = nullptr;
    }
    doc["timestamp"] = isoTime;

    String payload;
    serializeJson(doc, payload);

    int httpCode = http.PUT(payload);
    http.end();

    if (httpCode == HTTP_CODE_OK) {
        Serial.printf("[TELEMETRY] Sent: T=%.1f°C, H=%.1f%%, Soil=%.1f%%, Lux=%.0f, Vent=%d°\n",
                      data.temperature, data.air_humidity, data.soil_humidity, data.light_intensity, ventilationAngle);
        return true;
    } else {
        Serial.printf("[TELEMETRY] Failed to send. HTTP %d\n", httpCode);
        return false;
    }
}

bool sendStatusHeartbeat() {
    if (!isWiFiConnected() || !isAuthenticated) {
        return false;
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;
    String url = String(FIREBASE_HOST) + "/greenhouses/" + GREENHOUSE_ID + "/device/status.json?auth=" + idToken;

    if (!http.begin(client, url)) {
        return false;
    }
    http.addHeader("Content-Type", "application/json");

    char isoTime[30];
    bool clockSync = getISOTimestamp(isoTime, sizeof(isoTime));

    JsonDocument doc;
    doc["greenhouse_id"] = GREENHOUSE_ID;
    doc["uptime_seconds"] = millis() / 1000;
    doc["wifi_rssi"] = WiFi.RSSI();
    doc["firmware_version"] = FIRMWARE_VERSION;
    doc["clock_synchronized"] = clockSync;
    doc["free_heap_bytes"] = ESP.getFreeHeap();
    doc["status"] = "ONLINE";
    doc["timestamp"] = isoTime;

    String payload;
    serializeJson(doc, payload);

    int httpCode = http.PUT(payload);
    http.end();

    if (httpCode == HTTP_CODE_OK) {
        Serial.println("[HEARTBEAT] Device status published successfully.");
        return true;
    }
    return false;
}

bool pollPendingCommand(DeviceCommand& outCmd) {
    outCmd.hasCommand = false;
    if (!isWiFiConnected() || !isAuthenticated) {
        return false;
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;
    String url = String(FIREBASE_HOST) + "/greenhouses/" + GREENHOUSE_ID + "/commands/current.json?auth=" + idToken;

    if (!http.begin(client, url)) {
        return false;
    }

    int httpCode = http.GET();
    if (httpCode == HTTP_CODE_OK) {
        String response = http.getString();
        if (response != "null" && response.length() > 5) {
            JsonDocument doc;
            DeserializationError err = deserializeJson(doc, response);
            if (!err) {
                const char* status = doc["status"];
                const char* cmdId = doc["command_id"];
                
                // Only process commands with status PENDING and new command_id
                if (status && strcmp(status, "PENDING") == 0 && cmdId) {
                    if (strcmp(cmdId, lastProcessedCommandId) != 0) {
                        strncpy(outCmd.commandId, cmdId, sizeof(outCmd.commandId) - 1);
                        outCmd.targetAngle = doc["target_angle"] | 0;
                        outCmd.hasCommand = true;
                        strncpy(lastProcessedCommandId, cmdId, sizeof(lastProcessedCommandId) - 1);
                        
                        Serial.printf("[COMMAND] Ingested new command: ID=%s, TargetAngle=%d°\n", 
                                      outCmd.commandId, outCmd.targetAngle);
                    }
                }
            }
        }
    }
    http.end();
    return outCmd.hasCommand;
}

bool sendCommandAck(const char* commandId, int appliedAngle, const char* status) {
    if (!isWiFiConnected() || !isAuthenticated) {
        return false;
    }

    WiFiClientSecure client;
    client.setInsecure();

    HTTPClient http;
    String url = String(FIREBASE_HOST) + "/greenhouses/" + GREENHOUSE_ID + "/commands/ack.json?auth=" + idToken;

    if (!http.begin(client, url)) {
        return false;
    }
    http.addHeader("Content-Type", "application/json");

    char isoTime[30];
    getISOTimestamp(isoTime, sizeof(isoTime));

    JsonDocument doc;
    doc["command_id"] = commandId;
    doc["applied_angle"] = appliedAngle;
    doc["status"] = status;
    doc["error_message"] = nullptr;
    doc["acked_at"] = isoTime;

    String payload;
    serializeJson(doc, payload);

    int httpCode = http.PUT(payload);
    http.end();

    if (httpCode == HTTP_CODE_OK) {
        Serial.printf("[ACK] Published ACK for command %s (applied angle: %d°, status: %s)\n",
                      commandId, appliedAngle, status);
        return true;
    } else {
        Serial.printf("[ACK] Failed to publish ACK. HTTP %d\n", httpCode);
        return false;
    }
}
