#include "sensors.h"
#include <DHT.h>

static DHT dht(PIN_DHT, DHT22);
static SensorData latestData = {25.0f, 60.0f, 50.0f, 500.0f, false, 0};
static unsigned long lastDhtReadTime = 0;

// Moving average buffer for analog soil moisture
#define FILTER_WINDOW 5
static float soilBuffer[FILTER_WINDOW] = {50.0f, 50.0f, 50.0f, 50.0f, 50.0f};
static int soilBufIdx = 0;

void initSensors() {
    pinMode(PIN_LDR, INPUT);
    pinMode(PIN_SOIL_POT, INPUT);
    
    // Configure ADC attenuation for full 0 - 3.3V range on ADC1
    analogSetAttenuation(ADC_11db);
    
    dht.begin();
    Serial.println("[SENSORS] DHT22, LDR (GPIO34), and Soil Pot (GPIO35) initialized.");
}

float readSoilMoistureCalibrated() {
    int raw = analogRead(PIN_SOIL_POT);
    // In Wokwi simulation, potentiometer acts as soil moisture transducer
    // Raw ADC 0 -> 0.0%, Raw ADC 4095 -> 100.0%
    float pct = ((float)raw / 4095.0f) * 100.0f;
    pct = constrain(pct, 0.0f, 100.0f);

    // Update moving average filter
    soilBuffer[soilBufIdx] = pct;
    soilBufIdx = (soilBufIdx + 1) % FILTER_WINDOW;

    float avg = 0.0f;
    for (int i = 0; i < FILTER_WINDOW; i++) {
        avg += soilBuffer[i];
    }
    return avg / (float)FILTER_WINDOW;
}

float readLightIntensityLux() {
    int rawLdr = analogRead(PIN_LDR);
    // Wokwi photoresistor module: higher light = higher voltage on AO
    // Approximate calibrated conversion to Lux:
    float lux = ((float)rawLdr / 4095.0f) * 2000.0f;
    return constrain(lux, 0.0f, 10000.0f);
}

bool updateSensors() {
    unsigned long now = millis();
    
    // Enforce strict DHT22 timing: at least DHT_READ_INTERVAL_MS between queries
    if (now - lastDhtReadTime < DHT_READ_INTERVAL_MS) {
        return false;
    }
    lastDhtReadTime = now;

    float t = dht.readTemperature();
    float h = dht.readHumidity();

    // Check for sensor read failure without crashing
    if (isnan(t) || isnan(h)) {
        Serial.println("[SENSORS] Warning: DHT22 returned NaN. Maintaining cached temperature.");
        latestData.valid = false;
        // Keep previous valid temperature/humidity, but still read analog sensors
    } else {
        latestData.temperature = t;
        latestData.air_humidity = h;
        latestData.valid = true;
    }

    latestData.soil_humidity = readSoilMoistureCalibrated();
    latestData.light_intensity = readLightIntensityLux();
    latestData.timestamp = now;

    return true;
}

const SensorData& getLatestSensorData() {
    return latestData;
}
