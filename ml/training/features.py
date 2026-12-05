"""Shared causal feature engineering used by both ML training and live inference.

Strictly causal: every feature at index `t` uses only values at `<= t` (no future leakage).
"""

from datetime import datetime
import math
from typing import Any, Dict, List, Sequence

FEATURE_COLUMNS: List[str] = [
    "sin_hour",
    "cos_hour",
    "temperature",
    "air_humidity",
    "soil_humidity",
    "light_intensity",
    "ventilation_angle",
    "temp_lag_1",
    "temp_lag_2",
    "temp_lag_5",
    "hum_lag_1",
    "hum_lag_2",
    "hum_lag_5",
    "temp_roll_mean_6",
    "temp_roll_std_6",
    "hum_roll_mean_6",
    "temp_delta_1",
    "hum_delta_1",
]

MIN_HISTORY_FOR_FEATURES = 6


def _parse_ts(raw_ts: Any) -> datetime:
    if isinstance(raw_ts, datetime):
        return raw_ts
    return datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))


def _mean_std(values: Sequence[float]) -> tuple[float, float]:
    n = len(values)
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / n
    return mean, math.sqrt(var)


def build_feature_vector(window: Sequence[Dict[str, Any]]) -> List[float]:
    """Compute a single causal feature vector from at least 6 chronological readings."""
    if len(window) < MIN_HISTORY_FOR_FEATURES:
        raise ValueError(
            f"Need at least {MIN_HISTORY_FOR_FEATURES} chronological readings, got {len(window)}"
        )

    recent = window[-MIN_HISTORY_FOR_FEATURES:]
    cur = recent[-1]
    ts = _parse_ts(cur["timestamp"])
    hour_angle = 2.0 * math.pi * (ts.hour + ts.minute / 60.0) / 24.0

    temps = [float(r["temperature"]) for r in recent]
    hums = [float(r["air_humidity"]) for r in recent]
    temp_mean, temp_std = _mean_std(temps)
    hum_mean, _ = _mean_std(hums)

    return [
        math.sin(hour_angle),
        math.cos(hour_angle),
        temps[-1],
        hums[-1],
        float(cur["soil_humidity"]),
        float(cur["light_intensity"]),
        float(cur["ventilation_angle"]),
        temps[-2],  # t-1
        temps[-3],  # t-2
        temps[-6],  # t-5
        hums[-2],   # t-1
        hums[-3],   # t-2
        hums[-6],   # t-5
        temp_mean,
        temp_std,
        hum_mean,
        temps[-1] - temps[-2],
        hums[-1] - hums[-2],
    ]


def build_supervised_dataset(
    rows: Sequence[Dict[str, Any]],
    horizon_15m_steps: int = 3,
    horizon_30m_steps: int = 6,
) -> tuple[List[List[float]], List[List[float]], List[int]]:
    """Build causal feature matrix X, multi-step targets y_reg, and crop-risk labels y_cls.

    Crop Risk Index Labels (explicitly documented):
      0 = OPTIMAL (18°C <= temp <= 30°C and 40% <= humidity <= 80% and soil >= 35%)
      1 = MODERATE_STRESS (outside optimal but not severe)
      2 = HIGH_STRESS (temp > 35°C or temp < 14°C or soil < 25% or humidity < 30%)
    """
    X: List[List[float]] = []
    y_reg: List[List[float]] = []
    y_cls: List[int] = []

    max_idx = len(rows) - horizon_30m_steps
    for idx in range(MIN_HISTORY_FOR_FEATURES - 1, max_idx):
        window = rows[idx - (MIN_HISTORY_FOR_FEATURES - 1) : idx + 1]
        X.append(build_feature_vector(window))

        f15 = rows[idx + horizon_15m_steps]
        f30 = rows[idx + horizon_30m_steps]
        y_reg.append(
            [
                float(f15["temperature"]),
                float(f30["temperature"]),
                float(f15["air_humidity"]),
                float(f30["air_humidity"]),
            ]
        )

        cur = rows[idx]
        t = float(cur["temperature"])
        h = float(cur["air_humidity"])
        s = float(cur["soil_humidity"])
        if t > 35.0 or t < 14.0 or s < 25.0 or h < 30.0:
            risk = 2
        elif 18.0 <= t <= 30.0 and 40.0 <= h <= 80.0 and s >= 35.0:
            risk = 0
        else:
            risk = 1
        y_cls.append(risk)

    return X, y_reg, y_cls
