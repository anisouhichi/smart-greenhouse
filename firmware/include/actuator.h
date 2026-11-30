#ifndef ACTUATOR_H
#define ACTUATOR_H

#include <Arduino.h>
#include "config.h"

// Initialize servo PWM timer on GPIO18
void initActuator();

// Command servo to target angle with bounds checking [0, 90]
// Returns actual applied angle
int setVentilationAngle(int targetAngle);

// Get currently confirmed angle
int getCurrentVentilationAngle();

// Check if actuator is currently transitioning
bool isActuatorBusy();

// Non-blocking update called in main loop for smooth sweep
void updateActuator();

#endif // ACTUATOR_H
