#include "actuator.h"
#include <ESP32Servo.h>

static Servo ventServo;
static int currentAngle = 0;
static int targetAngle = 0;
static unsigned long lastStepTime = 0;
static const unsigned long STEP_INTERVAL_MS = 15; // Smooth sweep speed: 15ms per degree

void initActuator() {
    // Allow allocation of all timers for ESP32 PWM
    ESP32PWM::allocateTimer(0);
    ESP32PWM::allocateTimer(1);
    ESP32PWM::allocateTimer(2);
    ESP32PWM::allocateTimer(3);
    
    ventServo.setPeriodHertz(50); // Standard 50Hz servo frequency
    ventServo.attach(PIN_SERVO, 500, 2400); // Standard SG90 pulse widths (500us - 2400us)
    
    currentAngle = 0;
    targetAngle = 0;
    ventServo.write(0);
    
    Serial.println("[ACTUATOR] SG90 Servo attached to GPIO18 (angle: 0°).");
}

int setVentilationAngle(int angle) {
    // Enforce mechanical bounds [SERVO_MIN_ANGLE, SERVO_MAX_ANGLE] -> [0, 90]
    int safeAngle = constrain(angle, SERVO_MIN_ANGLE, SERVO_MAX_ANGLE);
    targetAngle = safeAngle;
    
    Serial.printf("[ACTUATOR] Setting target angle to %d° (Current: %d°)\n", targetAngle, currentAngle);
    return targetAngle;
}

int getCurrentVentilationAngle() {
    return currentAngle;
}

bool isActuatorBusy() {
    return currentAngle != targetAngle;
}

void updateActuator() {
    if (currentAngle == targetAngle) {
        return;
    }

    unsigned long now = millis();
    if (now - lastStepTime >= STEP_INTERVAL_MS) {
        lastStepTime = now;
        
        if (currentAngle < targetAngle) {
            currentAngle++;
        } else if (currentAngle > targetAngle) {
            currentAngle--;
        }
        
        ventServo.write(currentAngle);
    }
}
