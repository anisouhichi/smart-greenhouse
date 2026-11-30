"""Unit tests verifying ESP32 PlatformIO configuration, Wokwi diagram wiring, and ADC constraints."""

import json
import re
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FIRMWARE_DIR = REPO_ROOT / "firmware"
DIAGRAM_PATH = FIRMWARE_DIR / "diagram.json"
WOKWI_TOML_PATH = FIRMWARE_DIR / "wokwi.toml"
CONFIG_H_PATH = FIRMWARE_DIR / "include" / "config.h"


def test_wokwi_diagram_structure_and_parts() -> None:
    """Verify that diagram.json contains all required sensors and actuators."""
    assert DIAGRAM_PATH.is_file(), f"Expected diagram.json at {DIAGRAM_PATH}"
    with open(DIAGRAM_PATH, "r", encoding="utf-8") as f:
        diagram = json.load(f)

    assert "parts" in diagram
    assert "connections" in diagram

    part_types = [p.get("type") for p in diagram["parts"]]
    assert any("esp32" in t for t in part_types), "ESP32 board missing in diagram.json"
    assert "wokwi-dht22" in part_types, "DHT22 sensor missing in diagram.json"
    assert "wokwi-potentiometer" in part_types, "Soil potentiometer missing in diagram.json"
    assert "wokwi-photoresistor-sensor" in part_types, "Photoresistor (LDR) missing in diagram.json"
    assert "wokwi-servo" in part_types, "SG90 servo actuator missing in diagram.json"


def test_pin_assignments_and_adc1_constraint() -> None:
    """CRITICAL HARDWARE CONSTRAINT:
    ESP32 ADC2 is disabled when Wi-Fi is active. All analog inputs (LDR, Soil Pot)
    MUST use ADC1 pins (GPIO 32 - 39).
    DHT22 is digital on GPIO15.
    Servo PWM is on GPIO18.
    """
    with open(DIAGRAM_PATH, "r", encoding="utf-8") as f:
        diagram = json.load(f)

    connections = diagram["connections"]
    conn_map = {}
    for c in connections:
        if len(c) >= 2:
            conn_map[c[0]] = c[1]
            conn_map[c[1]] = c[0]

    # Verify DHT22 data pin is on GPIO15
    assert conn_map.get("dht:SDA") == "esp:15" or conn_map.get("esp:15") == "dht:SDA"

    # Verify Soil Potentiometer analog signal is on GPIO35 (ADC1_CH7)
    assert conn_map.get("pot:SIG") == "esp:35" or conn_map.get("esp:35") == "pot:SIG"

    # Verify LDR analog output is on GPIO34 (ADC1_CH6)
    assert conn_map.get("ldr:AO") == "esp:34" or conn_map.get("esp:34") == "ldr:AO"

    # Verify SG90 Servo PWM signal is on GPIO18
    assert conn_map.get("servo:PWM") == "esp:18" or conn_map.get("esp:18") == "servo:PWM"


def test_config_h_constants_and_timings() -> None:
    """Verify include/config.h pin constants and non-blocking timings."""
    assert CONFIG_H_PATH.is_file(), f"Expected config.h at {CONFIG_H_PATH}"
    content = CONFIG_H_PATH.read_text(encoding="utf-8")

    # Pin checks
    assert re.search(r"#define\s+PIN_DHT\s+15", content), "PIN_DHT must be 15"
    assert re.search(r"#define\s+PIN_LDR\s+34", content), "PIN_LDR must be 34 (ADC1)"
    assert re.search(r"#define\s+PIN_SOIL_POT\s+35", content), "PIN_SOIL_POT must be 35 (ADC1)"
    assert re.search(r"#define\s+PIN_SERVO\s+18", content), "PIN_SERVO must be 18"

    # Timings checks
    # DHT interval >= 2000 ms
    dht_match = re.search(r"#define\s+DHT_READ_INTERVAL_MS\s+(\d+)", content)
    assert dht_match and int(dht_match.group(1)) >= 2000, "DHT read interval must be >= 2000 ms"

    # Telemetry interval == 5000 ms (Spark plan quota safe)
    tel_match = re.search(r"#define\s+TELEMETRY_INTERVAL_MS\s+(\d+)", content)
    assert tel_match and int(tel_match.group(1)) == 5000, "Telemetry interval must be 5000 ms"

    # Command poll <= 3000 ms
    cmd_match = re.search(r"#define\s+COMMAND_POLL_INTERVAL_MS\s+(\d+)", content)
    assert cmd_match and int(cmd_match.group(1)) <= 3000, "Command poll must be <= 3000 ms"

    # Servo angle boundaries [0, 90]
    assert re.search(r"#define\s+SERVO_MIN_ANGLE\s+0", content), "SERVO_MIN_ANGLE must be 0"
    assert re.search(r"#define\s+SERVO_MAX_ANGLE\s+90", content), "SERVO_MAX_ANGLE must be 90"


def test_wokwi_toml_configuration() -> None:
    """Verify wokwi.toml exists and specifies valid firmware binary and elf paths."""
    assert WOKWI_TOML_PATH.is_file(), f"Expected wokwi.toml at {WOKWI_TOML_PATH}"
    content = WOKWI_TOML_PATH.read_text(encoding="utf-8")
    assert "firmware.bin" in content
    assert "firmware.elf" in content
