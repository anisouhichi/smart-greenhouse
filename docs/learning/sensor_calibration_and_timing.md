# Concept Note: Embedded IoT Timing, ADC Conflicts & Sensor Calibration

## 1. Context & Educational Motivation
Developing microclimate firmware on an ESP32 requires handling real physical transducer dynamics and hardware-level chip architecture constraints. Unlike high-level desktop software, microcontrollers operate with tight timing requirements, analog-to-digital converter (ADC) multiplexing limits, and non-blocking scheduling demands.

---

## 2. Sensor Timing: Why DHT22 Requires $\ge 2.0\text{ s}$ Between Queries

The **DHT22 (AM2302)** combines a capacitive humidity sensing element and a high-precision NTC thermistor.

### The Physics:
1. **Capacitive Dielectric Relaxation**: The polymer dielectric inside the capacitive humidity sensor absorbs and desorbs water molecules at a physical rate governed by environmental diffusion. Sampling faster than the equilibrium rate produces invalid capacitor discharge timings.
2. **Internal Heating**: The sensor internally performs an analog-to-digital conversion using a low-power 8-bit MCU. Querying it continuously produces localized Joule heating ($\approx +0.5\text{°C}$ to $+1.5\text{°C}$ error), skewing relative humidity measurements downward.
3. **Firmware Implementation**:
   Our firmware schedules reads using non-blocking `millis()`:
   ```cpp
   if (millis() - lastDhtReadTime < DHT_READ_INTERVAL_MS) {
       return false; // Yield and keep previous valid reading
   }
   ```
   If a reading momentarily fails (`isnan(t)` or `isnan(h)`), the system retains the previous valid sample and flags `valid: false` without crashing the microcontroller.

---

## 3. The ESP32 ADC Conflict: Why ADC1 Is Mandatory

The ESP32 microcontroller features two 12-bit Successive Approximation Register (SAR) ADCs:
- **ADC1**: 8 channels (GPIO 32, 33, 34, 35, 36, 37, 38, 39).
- **ADC2**: 10 channels (GPIO 0, 2, 4, 12, 13, 14, 15, 25, 26, 27).

### The Conflict:
The ESP32 Wi-Fi and Bluetooth radio sub-systems require the SAR ADC2 peripheral internally for analog RF calibration, power amplifier gain tuning, and RSSI calculations. 
When `WiFi.begin()` or `WiFi.mode(WIFI_STA)` is called, the ESP32 Wi-Fi driver claims exclusive control of ADC2. Any application call to `analogRead()` on an ADC2 pin will fail and return `0` or trigger erratic voltage drops.

### Architectural Solution:
All our analog sensors are strictly allocated to **ADC1**:
- **GPIO 34 (ADC1_CH6)**: Photoresistor (LDR) ambient light measurement.
- **GPIO 35 (ADC1_CH7)**: Soil moisture analog potentiometer.

---

## 4. Transducer Calibration: ADC to Engineering Units

### A. Soil Moisture Potentiometer Mapping
The potentiometer models a resistive/capacitive soil moisture probe. The ESP32 ADC provides 12-bit resolution ($0$ to $4095$ corresponding to $0.0\text{ V}$ to $3.3\text{ V}$ with `ADC_11db` attenuation).

$$\text{Moisture} (\%) = \left( \frac{\text{ADC}_{\text{raw}}}{4095} \right) \times 100\%$$

To smooth out electrical noise caused by Wi-Fi RF transmission spikes, we apply a 5-sample circular moving average filter:

$$\bar{M}_t = \frac{1}{N} \sum_{i=0}^{N-1} M_{t-i}, \quad N=5$$

### B. LDR Photoresistor Lux Approximation
A cadmium-sulfide (CdS) photoresistor exhibits a logarithmic resistance drop with incident illuminance:

$$R_{\text{LDR}} = R_0 \cdot E^{-\gamma}$$

In the Wokwi sensor module, the internal amplifier provides a linear voltage output proportional to illuminance. We calibrate the 12-bit reading to engineering Lux:

$$\text{Lux} = \text{constrain}\left(\frac{\text{ADC}_{\text{raw}}}{4095} \times 2000.0, \, 0, \, 10000\right)$$

---

## 5. Asynchronous Non-Blocking Scheduling vs. `delay()`

In beginner Arduino sketches, `delay(5000)` halts the CPU core completely. In an IoT system, this causes:
- Wi-Fi stack timeouts and packet drops.
- Ignored actuator commands from the server during the sleep window.
- Delayed watchdog timer resets, causing spontaneous hardware reboots.

Our firmware uses a **Cooperative Asynchronous Scheduler** driven by the monotonic hardware timer `millis()`:

```
Loop Cycle (every ~10ms):
  ├── updateSensors()     --> Reads DHT every 2500ms, smooths ADC
  ├── updateActuator()    --> Sweeps servo angle 1 degree every 15ms
  ├── Poll Commands       --> Checks Firebase every 2500ms
  ├── Send Telemetry      --> Transmits JSON payload every 5000ms
  └── yield()             --> Hands CPU back to FreeRTOS background tasks
```

---

## 6. Security & TLS in Simulation: `setInsecure()`

In production hardware, HTTPS verification requires embedding a trusted Root Certificate Authority (CA) bundle (e.g. Google Trust Services X.509 root CA) into ESP32 flash memory.

### Known Simulation Limitation:
In the Wokwi simulated virtual environment, allocating heavy X.509 certificate chains and performing 2048-bit RSA asymmetric handshake calculations in software emulation frequently leads to virtual heap exhaustion or timeout.
Therefore, `client.setInsecure()` is used specifically for the simulation target. All communication continues to run over TLS (HTTPS/port 443), while certificate chain verification is bypassed for the simulation.
