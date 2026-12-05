"""Realistic multi-day diurnal synthetic greenhouse microclimate generator.

Produces physically plausible temperature, air humidity, soil moisture, light intensity,
and ventilation louver time series at a fixed cadence (default 5 minutes) for offline
model development and benchmarking. All generated datasets are explicitly labeled synthetic.
"""

from datetime import datetime, timedelta, timezone
import math
import random
from typing import Dict, List


def generate_diurnal_dataset(
    days: int = 30,
    interval_minutes: int = 5,
    seed: int = 42,
    start_time: datetime | None = None,
) -> List[Dict[str, object]]:
    """Generate a chronological multi-day greenhouse telemetry dataset."""
    rng = random.Random(seed)
    steps_per_day = (24 * 60) // interval_minutes
    total_steps = days * steps_per_day
    t0 = start_time or datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)

    rows: List[Dict[str, object]] = []
    temp = 22.0
    soil = 65.0
    vent_angle = 0

    for step in range(total_steps):
        ts = t0 + timedelta(minutes=step * interval_minutes)
        hour_frac = ts.hour + ts.minute / 60.0

        # Solar irradiance peaks around 13:00 UTC and drops to 0 overnight
        solar_phase = max(0.0, math.sin(math.pi * (hour_frac - 6.0) / 14.0)) if 6.0 <= hour_frac <= 20.0 else 0.0
        cloud_factor = 0.85 + 0.15 * math.sin(step / 37.0)
        light_lux = round(max(0.0, 1200.0 * solar_phase * cloud_factor + rng.gauss(0.0, 18.0)), 1)

        # Target equilibrium temperature driven by solar gain + slow multi-day weather wave
        weather_offset = 2.5 * math.sin(2.0 * math.pi * step / (steps_per_day * 5.0))
        ambient_eq = 20.5 + weather_offset + 17.5 * solar_phase * cloud_factor
        cooling = 0.22 if vent_angle == 90 else 0.0
        temp = temp + 0.18 * (ambient_eq - temp) - cooling * max(0.0, temp - 25.0) * 0.15 + rng.gauss(0.0, 0.15)
        temp = round(max(-10.0, min(60.0, temp)), 2)

        # Hysteresis controller response matching backend rules (35°C open, 28°C close)
        if temp > 35.0:
            vent_angle = 90
        elif temp < 28.0:
            vent_angle = 0

        # Inverse relative humidity coupling with temperature
        rh_eq = 82.0 - 1.35 * (temp - 18.0)
        air_humidity = round(max(15.0, min(98.0, rh_eq + rng.gauss(0.0, 0.9))), 2)

        # Soil moisture evaporates faster during peak heat and resets on periodic irrigation
        soil -= 0.018 + 0.015 * solar_phase
        if soil < 32.0:
            soil = 72.0
        soil_clipped = round(max(5.0, min(95.0, soil + rng.gauss(0.0, 0.25))), 2)

        rows.append(
            {
                "greenhouse_id": "GH_001",
                "timestamp": ts.isoformat(),
                "temperature": temp,
                "air_humidity": air_humidity,
                "soil_humidity": soil_clipped,
                "light_intensity": light_lux,
                "ventilation_angle": vent_angle,
            }
        )

    return rows
