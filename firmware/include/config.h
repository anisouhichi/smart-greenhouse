#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

// ==============================================================================
// HARDWARE PIN DEFINITIONS (ESP32 DevKit v1)
// Constraint: Analog inputs MUST use ADC1 pins only (GPIO 32 - 39).
// ADC2 is shared with the Wi-Fi SAR peripheral and cannot be used when Wi-Fi is active.
// ==============================================================================
#define PIN_DHT          15  // DHT22 Data line (Digital IO)
#define PIN_LDR          34  // Photoresistor Analog Input (ADC1_CH6)
#define PIN_SOIL_POT     35  // Soil Moisture Potentiometer (ADC1_CH7)
#define PIN_SERVO        18  // SG90 PWM Actuator line

// ==============================================================================
// TASK SCHEDULING INTERVALS (milliseconds)
// Fully asynchronous cooperative non-blocking scheduling via millis()
// ==============================================================================
#define DHT_READ_INTERVAL_MS        2500UL   // DHT22 hardware requires >= 2000 ms between reads
#define TELEMETRY_INTERVAL_MS       5000UL   // Device telemetry publishing cadence (Spark quota safe)
#define COMMAND_POLL_INTERVAL_MS    2500UL   // Actuator command polling frequency
#define TOKEN_REFRESH_INTERVAL_MS   3000000UL // 50 minutes (Firebase idToken expires in 60 minutes)
#define STATUS_HEARTBEAT_MS         30000UL  // Device status / heartbeat publication (every 30s)

// ==============================================================================
// GREENHOUSE & FIRMWARE METADATA
// ==============================================================================
#define GREENHOUSE_ID       "GH_001"
#define FIRMWARE_VERSION    "1.0.0"

// ==============================================================================
// SENSOR CALIBRATION BOUNDARIES
// ==============================================================================
// ESP32 12-bit ADC range: 0 (0.0V) to 4095 (3.3V)
#define SOIL_ADC_DRY        4095.0f // Fully dry soil (highest resistance / voltage)
#define SOIL_ADC_WET        1200.0f // Fully saturated soil

// Photoresistor (LDR) Lux approximation calibration
// Using standard gamma curve approximation for GL5528 LDR + 10k resistor
#define LDR_LUX_MAX         5000.0f

// Actuator bounds
#define SERVO_MIN_ANGLE     0   // Fully closed ventilation louvers
#define SERVO_MAX_ANGLE     90  // Fully open ventilation louvers

// NTP Configuration (UTC ISO-8601)
#define NTP_SERVER_1        "pool.ntp.org"
#define NTP_SERVER_2        "time.nist.gov"
#define GMT_OFFSET_SEC      0
#define DAYLIGHT_OFFSET_SEC 0

#endif // CONFIG_H
