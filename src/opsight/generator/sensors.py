"""Sensor reading and threshold generation.

Thresholds are generated *before* readings so that readings can be placed deliberately
into normal, warning and critical bands.  That ordering is what makes threshold-reasoning
questions well-posed: the generator knows which equipment is in which band, and the
answer calculator re-derives it from the displayed numbers.
"""

from __future__ import annotations

from ..schemas import METRIC_UNITS, Metric, MetricThreshold
from .equipment import EquipmentType
from .seed import SeedStream

# Per-metric display precision.  Readings are rounded to this many decimals *before* the
# status is derived, so the number on screen and the number in the answer agree exactly.
METRIC_DECIMALS: dict[Metric, int] = {
    Metric.TEMPERATURE: 1,
    Metric.PRESSURE: 1,
    Metric.VIBRATION: 1,
    Metric.CURRENT: 1,
    Metric.POWER: 1,
}


def round_reading(metric: Metric, value: float) -> float:
    return round(value, METRIC_DECIMALS[metric])


def generate_thresholds(stream: SeedStream) -> dict[Metric, MetricThreshold]:
    """Thresholds are facility-wide and displayed on the dashboard."""
    temperature_warning = round(stream.uniform(72.0, 82.0), 1)
    temperature_critical = round(temperature_warning + stream.uniform(8.0, 16.0), 1)

    pressure_warning = round(stream.uniform(8.6, 9.6), 1)
    pressure_critical = round(pressure_warning + stream.uniform(1.0, 2.4), 1)

    vibration_warning = round(stream.uniform(4.2, 5.0), 1)
    vibration_critical = round(vibration_warning + stream.uniform(1.0, 2.0), 1)

    current_warning = round(stream.uniform(56.0, 64.0), 1)
    current_critical = round(current_warning + stream.uniform(6.0, 12.0), 1)

    power_warning = round(stream.uniform(38.0, 44.0), 1)
    power_critical = round(power_warning + stream.uniform(5.0, 10.0), 1)

    return {
        Metric.TEMPERATURE: MetricThreshold(
            warning=temperature_warning, critical=temperature_critical, unit=METRIC_UNITS[Metric.TEMPERATURE]
        ),
        Metric.PRESSURE: MetricThreshold(
            warning=pressure_warning, critical=pressure_critical, unit=METRIC_UNITS[Metric.PRESSURE]
        ),
        Metric.VIBRATION: MetricThreshold(
            warning=vibration_warning, critical=vibration_critical, unit=METRIC_UNITS[Metric.VIBRATION]
        ),
        Metric.CURRENT: MetricThreshold(
            warning=current_warning, critical=current_critical, unit=METRIC_UNITS[Metric.CURRENT]
        ),
        Metric.POWER: MetricThreshold(
            warning=power_warning, critical=power_critical, unit=METRIC_UNITS[Metric.POWER]
        ),
    }


def _band_value(
    stream: SeedStream,
    metric: Metric,
    threshold: MetricThreshold,
    band: str,
    envelope: tuple[float, float],
) -> float:
    """Draw a reading inside a named band, respecting the equipment's plausible envelope."""
    mean, sigma = envelope
    if band == "normal":
        upper = min(threshold.warning - 0.4, mean + 2.2 * sigma)
        lower = max(mean - 2.2 * sigma, upper - 3.0 * sigma)
        value = stream.uniform(lower, upper)
    elif band == "warning":
        value = stream.uniform(threshold.warning + 0.2, threshold.critical - 0.2)
    elif band == "critical":
        value = stream.uniform(threshold.critical + 0.3, threshold.critical + 0.3 + 2.0 * sigma)
    else:  # pragma: no cover - programming error
        raise ValueError(f"unknown band {band}")
    return round_reading(metric, max(value, 0.1))


def generate_readings(
    stream: SeedStream,
    equipment_type: EquipmentType,
    thresholds: dict[Metric, MetricThreshold],
    target_band: str,
    target_metric: Metric,
) -> dict[Metric, float]:
    """Generate one reading per metric.

    ``target_metric`` is placed in ``target_band``; every other metric is drawn from the
    equipment's normal envelope, with a small chance of drifting into warning so that
    dashboards are not uniformly clean.
    """
    envelopes = {
        Metric.TEMPERATURE: equipment_type.temperature,
        Metric.PRESSURE: equipment_type.pressure,
        Metric.VIBRATION: equipment_type.vibration,
        Metric.CURRENT: equipment_type.current,
        Metric.POWER: equipment_type.power,
    }
    readings: dict[Metric, float] = {}
    for metric in Metric:
        if metric is target_metric:
            readings[metric] = _band_value(stream, metric, thresholds[metric], target_band, envelopes[metric])
            continue
        drift = stream.random()
        if drift < 0.06:
            band = "warning"
        elif drift < 0.08:
            band = "critical"
        else:
            band = "normal"
        readings[metric] = _band_value(stream, metric, thresholds[metric], band, envelopes[metric])
    return readings


def generate_history(
    stream: SeedStream,
    readings: dict[Metric, float],
    metric: Metric,
    points: int,
    trend: str,
) -> list[float]:
    """A plausible history series that *ends* at the displayed current reading.

    The series is generated backwards from the current value so the chart and the numeric
    tile can never disagree, and so a trend question has a single unambiguous answer.
    """
    current = readings[metric]
    sigma = max(abs(current) * 0.035, 0.15)
    series: list[float] = [current]
    for _ in range(points - 1):
        previous = series[-1]
        if trend == "rising":
            step = stream.uniform(0.35, 1.0) * sigma
        elif trend == "falling":
            step = -stream.uniform(0.35, 1.0) * sigma
        else:
            step = stream.gauss(0.0, 0.55) * sigma
        series.append(previous - step)
    series.reverse()
    return [round_reading(metric, max(v, 0.05)) for v in series]


def generate_rate_series(stream: SeedStream, target: float, points: int, trend: str) -> list[float]:
    series: list[float] = [target]
    for _ in range(points - 1):
        previous = series[-1]
        if trend == "rising":
            step = stream.uniform(0.6, 1.8)
        elif trend == "falling":
            step = -stream.uniform(0.6, 1.8)
        else:
            step = stream.gauss(0.0, 1.1)
        series.append(previous - step)
    series.reverse()
    return [round(max(v, 1.0), 1) for v in series]
