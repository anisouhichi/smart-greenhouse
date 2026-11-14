#ifndef SECRETS_EXAMPLE_H
#define SECRETS_EXAMPLE_H

// ==============================================================================
// ESP32 FIRMWARE CREDENTIALS TEMPLATE
// Copy this file to firmware/include/secrets.h and fill in real values.
// secrets.h is strictly gitignored. NEVER commit real credentials.
// ==============================================================================

// WiFi Credentials (for Wokwi simulation, SSID is "Wokwi-GUEST" and password is empty)
#define WIFI_SSID "Wokwi-GUEST"
#define WIFI_PASSWORD ""

// Firebase Project Configuration
#define FIREBASE_HOST "https://your-project-id-default-rtdb.firebaseio.com"
#define FIREBASE_API_KEY "AIzaSyYourFirebaseWebApiKeyHere"

// Device Authentication (Firebase Auth Email/Password created for ESP32)
#define DEVICE_EMAIL "esp32-greenhouse-01@greenhouse.internal"
#define DEVICE_PASSWORD "StrongDevicePassword123!"

#endif // SECRETS_EXAMPLE_H
