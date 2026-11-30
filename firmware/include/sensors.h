#ifndef SENSORS_H
#define SENSORS_H

#include <Arduino.h>
#include "config.h"

struct SensorData {
    float temperature;       // °C
    float air_humidity;      // % RH
    float soil_humidity;     // % moisture
    float light_intensity;   // Lux (approximate)
    bool valid;              // True if all readings passed sanity check
    unsigned long timestamp; // millis() when acquired
};

// Initialize sensor pins and DHT driver
void initSensors();

// Asynchronous update called in main loop (non-blocking millis)
// Returns true when a new full measurement cycle completes
bool updateSensors();

// Access latest cached sensor readings
const SensorData& getLatestSensorData();

// Internal calibration functions
float readSoilMoistureCalibrated();
float readLightIntensityLux();

#endif // SENSORS_H
